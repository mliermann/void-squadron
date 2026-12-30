# Void Squadron Balance Telemetry Report

- **Directory**: `recordings_v3`
- **Runs analyzed**: 120
- **Total simulated time**: 20859.6 s
- **Kills / off-screen kills**: 12420 / 83 (0.67%)
- **Player hits / shield hits**: 231 / 18 (unfair: 28 = 12.1%, open==0: 0, wall-pinned: 5 = 2.2%, with bomb avail: 69)
- **Near-misses / min**: 3.0
- **Downtime**: 13.9% | **Peak enemies**: 31/80 | **Peak enemy bullets**: 148/250
- **Cap drops (enemy / e_bullet / p_bullet)**: 0 / 0 / 0
- **Shield aura blocked damage**: 146973 | **Extra lives**: 68 | **Rolls**: 556 | **Wave FF skipped**: 526.7s
- **Bombs used**: 279 (2.33/run, avg 5.34 kills & 20.8 bullets cleared)
- **Boss TTK (mean)**: stage boss 32.22s | mini-boss 16.67s
- **Pickups collected**: 1210/1670 (72.5%) | **Overflows**: 23
- **Avg file size**: telemetry `31.8 KB` | replay `13.1 KB`

## Baseline vs Candidate Diff

| Metric | Baseline | Candidate | Delta |
|---|---:|---:|---:|
| Total Player Hits | 227.0 | 231.0 | +4.0 |
| Openness==0 Hits | 0.0 | 0.0 | 0.0 |
| Unfair Hit % | 15.9 | 12.1 | -3.8 |
| Wall-Pinned Hit % | 0.4 | 2.2 | +1.8 |
| Off-Screen Kill % | 0.59 | 0.67 | +0.08 |
| Near Misses / Min | 2.6 | 3.0 | +0.4 |
| Bombs / Run | 2.9 | 2.33 | -0.57 |
| Avg Kills / Bomb | 5.22 | 5.34 | +0.12 |
| Downtime % | 18.2 | 13.9 | -4.3 |
| Wave Fast-Forward Skipped (s) | 0.0 | 526.7 | +526.7 |
| Extra Lives Earned | 444.0 | 68.0 | -376.0 |
| Pickups Spawned | 3302.0 | 1670.0 | -1632.0 |
| Pickup Overflows | 0.0 | 23.0 | +23.0 |
| Stage Boss Mean TTK (s) | 15.31 | 32.22 | +16.91 |
| Mini-Boss Mean TTK (s) | 9.43 | 16.67 | +7.24 |
| Peak Enemies | 32.0 | 31.0 | -1.0 |
| Peak Enemy Bullets | 139.0 | 148.0 | +9.0 |
| Pickup Collect % | 77.3 | 72.5 | -4.8 |
| Avg Telemetry Size (KB) | 34.2 | 31.8 | -2.4 |
| Avg Replay Size (KB) | 12.5 | 13.1 | +0.6 |

## Difficulty × Profile Matrix

| Difficulty | Profile | Runs | Mean Score | Median Score | Clear % | Hits/Run | Open==0 | WallPin | Bombs/Run | Unfair % | NM/min | Downtime % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| arcade | arcade_player | 10 | 137741.4 | 136795.0 | 80.0 | 1.9 | 0 | 0 | 2.4 | 15.8 | 2.7 | 13.7 |
| arcade | expert | 10 | 139374.5 | 143124.0 | 70.0 | 1.6 | 0 | 0 | 2.2 | 12.5 | 1.9 | 14.4 |
| arcade | novice | 10 | 41688.5 | 33092.5 | 0.0 | 3.5 | 0 | 0 | 2.3 | 8.6 | 7.3 | 16.6 |
| arcade | oracle_probe | 10 | 130895.4 | 129550.5 | 100.0 | 0.0 | 0 | 0 | 2.3 | 0.0 | 1.5 | 9.4 |
| casual | arcade_player | 10 | 99218.4 | 98856.5 | 100.0 | 0.4 | 0 | 0 | 3.3 | 0.0 | 1.5 | 23.7 |
| casual | expert | 10 | 95683.5 | 97117.5 | 100.0 | 0.3 | 0 | 0 | 1.5 | 0.0 | 0.8 | 21.3 |
| casual | novice | 10 | 48480.1 | 45248.5 | 10.0 | 4.4 | 0 | 0 | 3.7 | 9.1 | 5.5 | 26.5 |
| casual | oracle_probe | 10 | 94969.5 | 95556.5 | 100.0 | 0.0 | 0 | 0 | 1.1 | 0.0 | 0.5 | 18.8 |
| veteran | arcade_player | 10 | 183722.0 | 122560.0 | 20.0 | 3.3 | 0 | 0 | 2.5 | 12.1 | 5.6 | 8.3 |
| veteran | expert | 10 | 239546.7 | 241350.5 | 40.0 | 2.9 | 0 | 0 | 2.3 | 6.9 | 4.7 | 5.1 |
| veteran | novice | 10 | 41546.7 | 20427.0 | 0.0 | 3.3 | 0 | 0 | 2.1 | 18.2 | 9.9 | 12.5 |
| veteran | oracle_probe | 10 | 293995.7 | 263194.5 | 100.0 | 1.5 | 0 | 5 | 2.2 | 26.7 | 4.6 | 3.5 |

## Stage Breakdown

| Difficulty | Stage | Downtime % | Hits | Deaths | Mean Dur (s) | Mean Score Delta |
|---|---:|---:|---:|---:|---:|---:|
| arcade | 1 | 11.0 | 44 | 7 | 102.1 | 54040.5 |
| arcade | 2 | 15.3 | 26 | 8 | 88.2 | 70769.0 |
| casual | 1 | 19.4 | 31 | 2 | 98.1 | 40261.7 |
| casual | 2 | 25.6 | 20 | 7 | 84.6 | 46659.1 |
| veteran | 1 | 5.9 | 85 | 19 | 92.5 | 103147.3 |
| veteran | 2 | 4.9 | 25 | 5 | 112.7 | 164867.6 |

## Lethality Attribution

| Archetype | Pattern | Bullet Kind | Phase | Hits | Shields | Open==0 | Unfair % | Spawn % | Kill % | Kill/Spawn Ratio | Mean Openness | Mean TTI (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| interceptor | aimed_volley | dart | 1 | 42 | 5 | 0 | 19.0 | 16.6 | 18.2 | 1.1 | 0.715 | 0.018 |
| shield_carrier | fan_three | diamond | 1 | 34 | 1 | 0 | 14.7 | 8.4 | 14.7 | 1.75 | 0.555 | 0.024 |
| bomber | radial_ring | plasma | 1 | 29 | 2 | 0 | 10.3 | 12.6 | 12.6 | 0.99 | 0.702 | 0.024 |
| mini_boss | alternating_lanes | torpedo | 2 | 16 | 1 | 0 | 18.8 | 1.2 | 6.9 | 5.55 | 0.691 | 0.027 |
| swarm_drone | sine | collision | 1 | 16 | 1 | 0 | 0.0 | 29.3 | 6.9 | 0.24 | 0.941 | 0.181 |
| scout | aimed_single | orb | 1 | 13 | 0 | 0 | 7.7 | 9.3 | 5.6 | 0.61 | 0.865 | 0.025 |
| sniper | telegraphed_beam | lance | 1 | 11 | 1 | 0 | 36.4 | 10.7 | 4.8 | 0.45 | 0.792 | 0.011 |
| stage_boss | rotating_spiral | plasma | 4 | 11 | 1 | 0 | 0.0 | 1.1 | 4.8 | 4.22 | 0.799 | 0.031 |
| elite_ace | spiral_alternating | star | 1 | 10 | 2 | 0 | 10.0 | 3.7 | 4.3 | 1.18 | 0.618 | 0.012 |
| mini_boss | alternating_lanes | lance | 2 | 10 | 1 | 0 | 20.0 | 1.2 | 4.3 | 3.47 | 0.697 | 0.022 |
| mine_layer | drop_mine | mine | 1 | 8 | 1 | 0 | 0.0 | 7.1 | 3.5 | 0.49 | 0.685 | 0.196 |
| mini_boss | alternating_lanes | torpedo | 1 | 7 | 2 | 0 | 0.0 | 1.2 | 3.0 | 2.43 | 0.620 | 0.042 |
| mine_layer | diagonal_sweep | collision | 1 | 7 | 0 | 0 | 0.0 | 7.1 | 3.0 | 0.43 | 0.762 | - |
| bomber | drift_pause | collision | 1 | 5 | 0 | 0 | 0.0 | 12.6 | 2.2 | 0.17 | 0.700 | - |
| scout | straight | collision | 1 | 4 | 0 | 0 | 0.0 | 9.3 | 1.7 | 0.19 | 0.812 | 0.394 |
| stage_boss | rotating_spiral | lance | 3 | 4 | 0 | 0 | 25.0 | 1.1 | 1.7 | 1.54 | 0.854 | 0.027 |
| stage_boss | rotating_spiral | plasma | 3 | 2 | 0 | 0 | 0.0 | 1.1 | 0.9 | 0.77 | 0.750 | 0.070 |
| stage_boss | rotating_spiral | plasma | 2 | 1 | 0 | 0 | 0.0 | 1.1 | 0.4 | 0.38 | 0.917 | 0.000 |
| stage_boss | rotating_spiral | plasma | 1 | 1 | 0 | 0 | 0.0 | 1.1 | 0.4 | 0.38 | 1.000 | 0.000 |

## Enemy Lifecycle & TTK

| Archetype | Spawns | Kills | Escapes (Top/Bot) | Escape % | Mean TTK (s) | P90 TTK (s) |
|---|---:|---:|---:|---:|---:|---:|
| bomber | 1880 | 1599 | 206 (0/206) | 11.0 | 6.01 | 11.65 |
| elite_ace | 547 | 432 | 88 (88/0) | 16.1 | 4.64 | 8.68 |
| interceptor | 2466 | 1820 | 609 (609/0) | 24.7 | 2.07 | 4.04 |
| mine_layer | 1061 | 932 | 100 (0/100) | 9.4 | 4.69 | 8.73 |
| mini_boss | 186 | 174 | 0 (0/0) | 0.0 | 16.67 | 36.88 |
| scout | 1381 | 1179 | 193 (0/193) | 14.0 | 2.48 | 4.42 |
| shield_carrier | 1250 | 969 | 222 (222/0) | 17.8 | 4.5 | 8.24 |
| sniper | 1591 | 1535 | 0 (0/0) | 0.0 | 6.11 | 13.05 |
| stage_boss | 168 | 164 | 0 (0/0) | 0.0 | 32.22 | 52.99 |
| swarm_drone | 4369 | 3616 | 707 (0/707) | 16.2 | 1.8 | 3.48 |

## Weapon Kill & Damage Attribution

| Weapon | Kills | Kill % | Damage | Damage % |
|---|---:|---:|---:|---:|
| primary_laser | 4641 | 37.4 | 375037 | 32.5 |
| homing_missiles | 1795 | 14.5 | 178555 | 15.5 |
| rapid_pulse | 1748 | 14.1 | 204105 | 17.7 |
| spread_shot | 1594 | 12.8 | 178606 | 15.5 |
| bomb | 1489 | 12.0 | 78062 | 6.8 |
| piercing_beam | 1153 | 9.3 | 138536 | 12.0 |

## Spatial Heatmaps (6×8 playfield bins)

**Player Occupancy** (top = screen top, max=20114)
```
|            |
|            |
|            |
|..        ..|
|............|
|............|
|..%%@@@@##..|
|..--====--..|
```

**Player Hits** (top = screen top, max=27)
```
|            |
|            |
|            |
|            |
|..          |
|..::::==..::|
|--%%%%@@##==|
|..@@++**++..|
```

**Enemy Spawns** (top = screen top, max=3477)
```
|++##@@@@++--|
|            |
|            |
|            |
|            |
|            |
|            |
|            |
```

## Automated Tuning Flags

- OVER_LETHAL: `mini_boss` / `alternating_lanes` kill/spawn ratio is 5.55x (threshold 2.5x).
- UNFAIR_HIT_RISK: `sniper` / `telegraphed_beam` (`lance`) has 36.4% unfair hits (4/11).
- OVER_LETHAL: `stage_boss` / `rotating_spiral` kill/spawn ratio is 4.22x (threshold 2.5x).
- OVER_LETHAL: `mini_boss` / `alternating_lanes` kill/spawn ratio is 3.47x (threshold 2.5x).
- UNFAIR_HIT_RISK: `stage_boss` / `rotating_spiral` (`lance`) has 25.0% unfair hits (1/4).
