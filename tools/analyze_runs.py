#!/usr/bin/env python3
"""Pure-stdlib balance analyzer and diff reporter for Void Squadron telemetry runs (schema v1 & v2)."""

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
SAFE_MARGIN_X = 24.0
SAFE_MARGIN_BOTTOM = 40.0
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
    return sorted(
        p for p in directory.rglob("*")
        if p.is_file() and (p.name.endswith(".telemetry.jsonl.gz") or p.name.endswith(".telemetry.jsonl"))
    )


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
    strict_unfair: bool = False,
    escape_warn: float = 0.35,
    kill_ratio_warn: float = 2.5,
    cap_warn: float = 0.90,
) -> dict[str, Any]:
    files = _find_telemetry_files(directory)
    if not files:
        raise ValueError(f"No *.telemetry.jsonl(.gz) files found in {directory}")

    telemetry_bytes = sum(p.stat().st_size for p in files)
    replay_files = sorted(directory.rglob("*.replay.json.gz"))
    replay_bytes = sum(p.stat().st_size for p in replay_files)

    runs: list[dict[str, Any]] = []
    by_group: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "runs": 0,
            "scores": [],
            "stages": [],
            "durations_s": [],
            "hits": 0,
            "open_zero_hits": 0,
            "wall_pinned_hits": 0,
            "shield_hits": 0,
            "near_misses": 0,
            "bombs_used": 0,
            "rolls_used": 0,
            "extra_lives": 0,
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
    arch_escapes_top: Counter[str] = Counter()
    arch_escapes_bottom: Counter[str] = Counter()
    arch_ttk: dict[str, list[float]] = defaultdict(list)
    weapon_kills: Counter[str] = Counter()
    weapon_damage: Counter[str] = Counter()
    pickup_stats: dict[str, Counter[str]] = defaultdict(Counter)
    by_stage: dict[tuple[str, int], dict[str, Any]] = defaultdict(
        lambda: {"samples": 0, "downtime": 0, "hits": 0, "deaths": 0, "dur_s": [], "score_delta": []}
    )

    lethality: dict[tuple[str, str, str, int], dict[str, Any]] = defaultdict(
        lambda: {
            "hits": 0,
            "shield_hits": 0,
            "unfair_hits": 0,
            "open_zero_hits": 0,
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
    enemy_cap_drops = 0
    enemy_bullet_cap_drops = 0
    player_bullet_cap_drops = 0
    shield_aura_blocked = 0

    total_kills = 0
    off_screen_kills = 0
    total_hits = 0
    total_open_zero_hits = 0
    total_wall_pinned_hits = 0
    total_hits_with_bomb = 0
    total_shield_hits = 0
    total_unfair_hits = 0
    total_near_misses = 0
    total_bombs = 0
    total_bomb_kills = 0
    total_bomb_bullets = 0
    total_rolls = 0
    total_extra_lives = 0
    total_pickups_spawned = 0
    total_pickups_collected = 0
    total_pickup_overflows = 0
    total_wave_ff_ticks = 0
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
        last_sample: dict[str, Any] | None = None
        sorted_samples = sorted(samples, key=lambda s: int(s.get("tick", 0)))

        for ev in events:
            ev_tick = int(ev.get("tick", 0))
            while sample_idx < len(sorted_samples) and int(sorted_samples[sample_idx].get("tick", 0)) < ev_tick:
                last_sample = sorted_samples[sample_idx]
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
                total_kills += 1
                ey = float(ev.get("y", 360.0))
                if ev.get("off_screen") or ey > LOGICAL_HEIGHT or ey < 0.0:
                    off_screen_kills += 1
                wsrc = str(ev.get("weapon_source", "") or "unknown")
                weapon_kills[wsrc] += 1
                arch_ttk[arch].append(float(ev.get("ttl_alive", 0)) / TICKS_PER_SECOND)
            elif kind == "enemy_escaped":
                arch = str(ev.get("archetype", "unknown"))
                arch_escapes[arch] += 1
                if ev.get("exit") == "top":
                    arch_escapes_top[arch] += 1
                else:
                    arch_escapes_bottom[arch] += 1
            elif kind == "near_miss":
                total_near_misses += 1
                grp["near_misses"] += 1
            elif kind == "bomb_used":
                total_bombs += 1
                grp["bombs_used"] += 1
                total_bomb_kills += int(ev.get("enemies_killed", 0))
                total_bomb_bullets += int(ev.get("bullets_cleared", 0))
            elif kind == "player_roll":
                total_rolls += 1
                grp["rolls_used"] += 1
            elif kind == "extra_life":
                total_extra_lives += 1
                grp["extra_lives"] += 1
            elif kind == "run_counters":
                enemy_cap_drops += int(ev.get("enemy_cap_drops", 0))
                enemy_bullet_cap_drops += int(ev.get("enemy_bullet_cap_drops", 0))
                player_bullet_cap_drops += int(ev.get("player_bullet_cap_drops", 0))
                shield_aura_blocked += int(ev.get("shield_aura_blocked_damage", 0))
                total_pickup_overflows += int(ev.get("pickup_overflow_count", 0))
                total_wave_ff_ticks += int(ev.get("wave_fast_forward_ticks", 0))
                wdmg = ev.get("weapon_damage")
                if isinstance(wdmg, dict):
                    for wname, val in wdmg.items():
                        weapon_damage[str(wname)] += int(val)
            elif kind == "stage_summary":
                st = int(ev.get("stage", 1))
                if st in (1, 2):
                    by_stage[(difficulty, st)]["dur_s"].append(float(ev.get("duration_s", 0.0)))
                    by_stage[(difficulty, st)]["score_delta"].append(int(ev.get("score_delta", 0)))
            elif kind == "pickup_spawned":
                pid = str(ev.get("pickup_id", "unknown"))
                pickup_stats[pid]["spawned"] += 1
                total_pickups_spawned += 1
                grp["pickups_spawned"] += 1
            elif kind == "pickup_collected":
                pid = str(ev.get("pickup_id", "unknown"))
                pickup_stats[pid]["collected"] += 1
                total_pickups_collected += 1
                grp["pickups_collected"] += 1
            elif kind == "pickup_missed":
                pid = str(ev.get("pickup_id", "unknown"))
                pickup_stats[pid]["missed"] += 1
            elif kind in ("player_hit", "shield_hit"):
                arch = str(ev.get("source_archetype", "") or "unknown")
                pattern = str(ev.get("source_pattern", "") or "unknown")
                bkind = str(ev.get("bullet_kind", "") or ev.get("cause", "hit"))
                phase = int(ev.get("source_phase", 0) or 0)
                openness = ev.get("openness")
                reach = ev.get("reachability")
                min_tti = ev.get("min_tti")
                hx = float(ev.get("x", 240.0))
                hy = float(ev.get("y", 96.0))
                open_zero = openness is not None and float(openness) <= 0.0
                wall_pinned = bool(
                    ev.get("wall_clamped_x")
                    or ev.get("wall_clamped_y")
                    or hx <= SAFE_MARGIN_X + 1.0
                    or hx >= LOGICAL_WIDTH - SAFE_MARGIN_X - 1.0
                    or hy <= SAFE_MARGIN_BOTTOM + 1.0
                )
                prev_tti = last_sample.get("min_tti") if last_sample else None
                prev_reach = last_sample.get("reachability") if last_sample else None
                if strict_unfair:
                    is_unfair = open_zero or (reach is not None and float(reach) > 1.0)
                elif prev_reach is not None:
                    is_unfair = open_zero or float(prev_reach) > 1.0
                else:
                    is_unfair = open_zero or (prev_tti is not None and float(prev_tti) < unfair_tti)

                entry = lethality[(arch, pattern, bkind, phase)]
                if kind == "player_hit":
                    entry["hits"] += 1
                    total_hits += 1
                    grp["hits"] += 1
                    st = int(ev.get("stage", 1))
                    if st in (1, 2):
                        by_stage[(difficulty, st)]["hits"] += 1
                        if int(ev.get("lives_remaining", 1)) <= 0:
                            by_stage[(difficulty, st)]["deaths"] += 1
                    cause_hits[str(ev.get("cause", "unknown"))] += 1
                    cx, ry = _bin_xy(hx, hy, cols, rows)
                    hm_hits[ry][cx] += 1
                    if open_zero:
                        entry["open_zero_hits"] += 1
                        total_open_zero_hits += 1
                        grp["open_zero_hits"] += 1
                    if wall_pinned:
                        total_wall_pinned_hits += 1
                        grp["wall_pinned_hits"] += 1
                    bombs_rem = ev.get("bombs_remaining")
                    if bombs_rem is None and last_sample is not None:
                        bombs_rem = last_sample.get("bombs", 0)
                    if bombs_rem is not None and int(bombs_rem) > 0:
                        total_hits_with_bomb += 1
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
            st = int(smp.get("stage", 1))
            if st in (1, 2):
                by_stage[(difficulty, st)]["samples"] += 1
                if smp.get("downtime"):
                    by_stage[(difficulty, st)]["downtime"] += 1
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
                "open_zero_hits": stat["open_zero_hits"],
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
                "escapes_top": arch_escapes_top[arch],
                "escapes_bottom": arch_escapes_bottom[arch],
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
                "median_score": round(_percentile([float(x) for x in grp["scores"]], 50.0), 1),
                "mean_stage": round(sum(grp["stages"]) / max(1, n), 2),
                "clear_rate_pct": round((grp["clears"] / max(1, n)) * 100.0, 1),
                "game_over_rate_pct": round((grp["game_overs"] / max(1, n)) * 100.0, 1),
                "mean_duration_s": round(sum(grp["durations_s"]) / max(1, n), 1),
                "hits_per_run": round(grp["hits"] / max(1, n), 2),
                "open_zero_hits": grp["open_zero_hits"],
                "wall_pinned_hits": grp["wall_pinned_hits"],
                "bombs_per_run": round(grp["bombs_used"] / max(1, n), 2),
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

    stage_rows: list[dict[str, Any]] = []
    for (diff, st), sdata in sorted(by_stage.items()):
        durs = sdata["dur_s"]
        sds = sdata["score_delta"]
        stage_rows.append(
            {
                "difficulty": diff,
                "stage": st,
                "downtime_pct": round((sdata["downtime"] / max(1, sdata["samples"])) * 100.0, 1),
                "hits": sdata["hits"],
                "deaths": sdata["deaths"],
                "mean_dur_s": round(sum(durs) / len(durs), 1) if durs else None,
                "mean_score_delta": round(sum(sds) / len(sds), 1) if sds else None,
            }
        )

    # Automated tuning flags
    flags: list[str] = []
    off_screen_pct = round((off_screen_kills / max(1, total_kills)) * 100.0, 2)
    wall_pinned_pct = round((total_wall_pinned_hits / max(1, total_hits)) * 100.0, 1) if total_hits else 0.0
    if off_screen_pct >= 5.0:
        flags.append(f"OFF_SCREEN_KILLS: {off_screen_kills}/{total_kills} ({off_screen_pct}%) occurred outside the viewport.")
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

    boss_ttks = arch_ttk.get("stage_boss", [])
    mini_ttks = arch_ttk.get("mini_boss", [])
    avg_replay_kb = round((replay_bytes / len(replay_files) / 1024.0), 1) if replay_files else 0.0
    avg_tel_kb = round((telemetry_bytes / len(files) / 1024.0), 1)

    return {
        "directory": str(directory),
        "run_count": len(runs),
        "thresholds": {
            "unfair_tti_s": unfair_tti,
            "strict_unfair": strict_unfair,
            "escape_warn": escape_warn,
            "kill_ratio_warn": kill_ratio_warn,
            "cap_warn": cap_warn,
        },
        "overview": {
            "total_duration_s": round(total_ticks / TICKS_PER_SECOND, 1),
            "total_spawns": total_spawns,
            "total_kills": total_kills,
            "off_screen_kills": off_screen_kills,
            "off_screen_kill_pct": off_screen_pct,
            "total_hits": total_hits,
            "open_zero_hits": total_open_zero_hits,
            "wall_pinned_hits": total_wall_pinned_hits,
            "wall_pinned_hit_pct": wall_pinned_pct,
            "hits_with_bomb_available": total_hits_with_bomb,
            "total_shield_hits": total_shield_hits,
            "total_unfair_hits": total_unfair_hits,
            "unfair_hit_pct": round((total_unfair_hits / max(1, total_hits)) * 100.0, 1) if total_hits else 0.0,
            "near_misses_per_min": round(total_near_misses / total_minutes, 1),
            "bombs_used": total_bombs,
            "bombs_per_run": round(total_bombs / max(1, len(runs)), 2),
            "avg_bomb_kills": round(total_bomb_kills / max(1, total_bombs), 2) if total_bombs else 0.0,
            "avg_bomb_bullets": round(total_bomb_bullets / max(1, total_bombs), 1) if total_bombs else 0.0,
            "rolls_used": total_rolls,
            "extra_lives_earned": total_extra_lives,
            "downtime_pct": downtime_pct,
            "peak_enemies": peak_enemies,
            "peak_enemy_bullets": peak_enemy_bullets,
            "enemy_cap_drops": enemy_cap_drops,
            "enemy_bullet_cap_drops": enemy_bullet_cap_drops,
            "player_bullet_cap_drops": player_bullet_cap_drops,
            "shield_aura_blocked_damage": shield_aura_blocked,
            "pickup_spawned": total_pickups_spawned,
            "pickup_collected": total_pickups_collected,
            "pickup_overflow_count": total_pickup_overflows,
            "wave_fast_forward_s": round(total_wave_ff_ticks / TICKS_PER_SECOND, 1),
            "pickup_collect_pct": round((total_pickups_collected / max(1, total_pickups_spawned)) * 100.0, 1)
            if total_pickups_spawned
            else 0.0,
            "stage_boss_mean_ttk_s": round(sum(boss_ttks) / len(boss_ttks), 2) if boss_ttks else 0.0,
            "mini_boss_mean_ttk_s": round(sum(mini_ttks) / len(mini_ttks), 2) if mini_ttks else 0.0,
            "avg_telemetry_kb": avg_tel_kb,
            "avg_replay_kb": avg_replay_kb,
            "hits_by_cause": dict(cause_hits),
        },
        "matrix": matrix_rows,
        "stages": stage_rows,
        "lethality": lethality_rows,
        "enemies": enemy_rows,
        "weapon_kills": dict(weapon_kills.most_common()),
        "weapon_damage": dict(weapon_damage.most_common()),
        "pickups": {
            pid: {
                "spawned": c["spawned"],
                "collected": c["collected"],
                "missed": c["missed"],
                "collect_pct": round((c["collected"] / max(1, c["spawned"])) * 100.0, 1),
            }
            for pid, c in sorted(pickup_stats.items())
        },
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
        ("open_zero_hits", "Openness==0 Hits"),
        ("unfair_hit_pct", "Unfair Hit %"),
        ("wall_pinned_hit_pct", "Wall-Pinned Hit %"),
        ("off_screen_kill_pct", "Off-Screen Kill %"),
        ("near_misses_per_min", "Near Misses / Min"),
        ("bombs_per_run", "Bombs / Run"),
        ("avg_bomb_kills", "Avg Kills / Bomb"),
        ("downtime_pct", "Downtime %"),
        ("wave_fast_forward_s", "Wave Fast-Forward Skipped (s)"),
        ("extra_lives_earned", "Extra Lives Earned"),
        ("pickup_spawned", "Pickups Spawned"),
        ("pickup_overflow_count", "Pickup Overflows"),
        ("stage_boss_mean_ttk_s", "Stage Boss Mean TTK (s)"),
        ("mini_boss_mean_ttk_s", "Mini-Boss Mean TTK (s)"),
        ("peak_enemies", "Peak Enemies"),
        ("peak_enemy_bullets", "Peak Enemy Bullets"),
        ("pickup_collect_pct", "Pickup Collect %"),
        ("avg_telemetry_kb", "Avg Telemetry Size (KB)"),
        ("avg_replay_kb", "Avg Replay Size (KB)"),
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
        f"- **Kills / off-screen kills**: {ov['total_kills']} / {ov['off_screen_kills']} ({ov['off_screen_kill_pct']}%)",
        f"- **Player hits / shield hits**: {ov['total_hits']} / {ov['total_shield_hits']} "
        f"(unfair: {ov['total_unfair_hits']} = {ov['unfair_hit_pct']}%, open==0: {ov['open_zero_hits']}, "
        f"wall-pinned: {ov['wall_pinned_hits']} = {ov['wall_pinned_hit_pct']}%, "
        f"with bomb avail: {ov['hits_with_bomb_available']})",
        f"- **Near-misses / min**: {ov['near_misses_per_min']}",
        f"- **Downtime**: {ov['downtime_pct']}% | **Peak enemies**: {ov['peak_enemies']}/{MAX_ENEMIES} | "
        f"**Peak enemy bullets**: {ov['peak_enemy_bullets']}/{MAX_ENEMY_BULLETS}",
        f"- **Cap drops (enemy / e_bullet / p_bullet)**: {ov['enemy_cap_drops']} / "
        f"{ov['enemy_bullet_cap_drops']} / {ov['player_bullet_cap_drops']}",
        f"- **Shield aura blocked damage**: {ov['shield_aura_blocked_damage']} | "
        f"**Extra lives**: {ov['extra_lives_earned']} | **Rolls**: {ov['rolls_used']} | "
        f"**Wave FF skipped**: {ov.get('wave_fast_forward_s', 0.0)}s",
        f"- **Bombs used**: {ov['bombs_used']} ({ov['bombs_per_run']}/run, "
        f"avg {ov['avg_bomb_kills']} kills & {ov['avg_bomb_bullets']} bullets cleared)",
        f"- **Boss TTK (mean)**: stage boss {ov['stage_boss_mean_ttk_s']}s | mini-boss {ov['mini_boss_mean_ttk_s']}s",
        f"- **Pickups collected**: {ov['pickup_collected']}/{ov['pickup_spawned']} ({ov['pickup_collect_pct']}%) | "
        f"**Overflows**: {ov.get('pickup_overflow_count', 0)}",
        f"- **Avg file size**: telemetry `{ov['avg_telemetry_kb']} KB` | replay `{ov['avg_replay_kb']} KB`",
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
            "| Difficulty | Profile | Runs | Mean Score | Median Score | Clear % | Hits/Run | Open==0 | WallPin | Bombs/Run | Unfair % | NM/min | Downtime % |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in report["matrix"]:
        lines.append(
            f"| {row['difficulty']} | {row['profile']} | {row['runs']} | {row['mean_score']} | "
            f"{row['median_score']} | {row['clear_rate_pct']} | {row['hits_per_run']} | "
            f"{row['open_zero_hits']} | {row['wall_pinned_hits']} | {row['bombs_per_run']} | "
            f"{row['unfair_hit_pct']} | {row['near_misses_per_min']} | {row['downtime_pct']} |"
        )
    lines.append("")

    lines.extend(
        [
            "## Stage Breakdown",
            "",
            "| Difficulty | Stage | Downtime % | Hits | Deaths | Mean Dur (s) | Mean Score Delta |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in report["stages"]:
        dur_s = f"{row['mean_dur_s']}" if row["mean_dur_s"] is not None else "-"
        sd_s = f"{row['mean_score_delta']}" if row["mean_score_delta"] is not None else "-"
        lines.append(
            f"| {row['difficulty']} | {row['stage']} | {row['downtime_pct']} | {row['hits']} | "
            f"{row['deaths']} | {dur_s} | {sd_s} |"
        )
    lines.append("")

    lines.extend(
        [
            "## Lethality Attribution",
            "",
            "| Archetype | Pattern | Bullet Kind | Phase | Hits | Shields | Open==0 | Unfair % | Spawn % | Kill % | Kill/Spawn Ratio | Mean Openness | Mean TTI (s) |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    if report["lethality"]:
        for row in report["lethality"]:
            open_str = f"{row['mean_openness']:.3f}" if row["mean_openness"] is not None else "-"
            tti_str = f"{row['mean_tti']:.3f}" if row["mean_tti"] is not None else "-"
            lines.append(
                f"| {row['archetype']} | {row['pattern']} | {row['bullet_kind']} | {row['phase']} | "
                f"{row['hits']} | {row['shield_hits']} | {row['open_zero_hits']} | {row['unfair_pct']} | "
                f"{row['spawn_share_pct']} | {row['kill_share_pct']} | {row['kill_spawn_ratio']} | {open_str} | {tti_str} |"
            )
    else:
        lines.append("| (none) | - | - | - | 0 | 0 | 0 | 0.0 | - | - | - | - | - |")
    lines.append("")

    lines.extend(
        [
            "## Enemy Lifecycle & TTK",
            "",
            "| Archetype | Spawns | Kills | Escapes (Top/Bot) | Escape % | Mean TTK (s) | P90 TTK (s) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in report["enemies"]:
        esc_str = f"{row['escapes']} ({row['escapes_top']}/{row['escapes_bottom']})"
        lines.append(
            f"| {row['archetype']} | {row['spawns']} | {row['kills']} | {esc_str} | "
            f"{row['escape_rate'] * 100:.1f} | {row['mean_ttk_s']} | {row['p90_ttk_s']} |"
        )
    lines.append("")

    if report["weapon_kills"] or report.get("weapon_damage"):
        wdmg_map = report.get("weapon_damage", {})
        wkill_map = report["weapon_kills"]
        all_weapons = sorted(
            set(wkill_map) | set(wdmg_map),
            key=lambda w: (wkill_map.get(w, 0), wdmg_map.get(w, 0)),
            reverse=True,
        )
        tot_wk = max(1, sum(wkill_map.values()))
        tot_wd = max(1, sum(wdmg_map.values()))
        lines.extend(
            [
                "## Weapon Kill & Damage Attribution",
                "",
                "| Weapon | Kills | Kill % | Damage | Damage % |",
                "|---|---:|---:|---:|---:|",
            ]
        )
        for wname in all_weapons:
            cnt = wkill_map.get(wname, 0)
            dmg_v = wdmg_map.get(wname, 0)
            dmg_pct = f"{dmg_v / tot_wd * 100:.1f}" if wdmg_map else "-"
            lines.append(
                f"| {wname} | {cnt} | {cnt / tot_wk * 100:.1f} | {dmg_v} | {dmg_pct} |"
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
            "open_zero_hits",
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
                row["open_zero_hits"],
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
    parser.add_argument("--unfair-tti", type=float, default=0.25, help="Unfair time-to-impact threshold (v1 fallback).")
    parser.add_argument("--strict-unfair", action="store_true", help="Only count openness==0 or impact reachability>1.0.")
    parser.add_argument("--escape-warn", type=float, default=0.35, help="Escape rate warning threshold.")
    parser.add_argument("--kill-ratio-warn", type=float, default=2.5, help="Kill-share / spawn-share warning threshold.")
    parser.add_argument("--cap-warn", type=float, default=0.90, help="Cap saturation fraction threshold.")
    args = parser.parse_args(argv)

    report = analyze_directory(
        Path(args.input),
        unfair_tti=args.unfair_tti,
        strict_unfair=args.strict_unfair,
        escape_warn=args.escape_warn,
        kill_ratio_warn=args.kill_ratio_warn,
        cap_warn=args.cap_warn,
    )
    diff_rows = None
    if args.diff:
        baseline = analyze_directory(
            Path(args.diff),
            unfair_tti=args.unfair_tti,
            strict_unfair=args.strict_unfair,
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
