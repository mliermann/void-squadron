# Void Squadron Balance Telemetry Report

- **Directory**: `recordings_v2`
- **Runs analyzed**: 120
- **Total simulated time**: 20973.7 s
- **Kills / off-screen kills**: 17589 / 104 (0.59%)
- **Player hits / shield hits**: 227 / 24 (unfair: 36 = 15.9%, open==0: 0, wall-pinned: 1 = 0.4%, with bomb avail: 101)
- **Near-misses / min**: 2.6
- **Downtime**: 18.2% | **Peak enemies**: 32/80 | **Peak enemy bullets**: 139/250
- **Cap drops (enemy / e_bullet / p_bullet)**: 0 / 0 / 0
- **Shield aura blocked damage**: 97834 | **Extra lives**: 444 | **Rolls**: 407
- **Bombs used**: 348 (2.9/run, avg 5.22 kills & 21.1 bullets cleared)
- **Boss TTK (mean)**: stage boss 15.31s | mini-boss 9.43s
- **Pickups collected**: 2554/3302 (77.3%)
- **Avg file size**: telemetry `34.2 KB` | replay `12.5 KB`

## Baseline vs Candidate Diff

| Metric | Baseline | Candidate | Delta |
|---|---:|---:|---:|
| Total Player Hits | 199.0 | 227.0 | +28.0 |
| Openness==0 Hits | 2.0 | 0.0 | -2.0 |
| Unfair Hit % | 43.2 | 15.9 | -27.3 |
| Wall-Pinned Hit % | 6.5 | 0.4 | -6.1 |
| Off-Screen Kill % | 15.04 | 0.59 | -14.45 |
| Near Misses / Min | 1.9 | 2.6 | +0.7 |
| Bombs / Run | 3.12 | 2.9 | -0.22 |
| Avg Kills / Bomb | 5.58 | 5.22 | -0.36 |
| Downtime % | 21.9 | 18.2 | -3.7 |
| Stage Boss Mean TTK (s) | 13.18 | 15.31 | +2.13 |
| Peak Enemies | 44.0 | 32.0 | -12.0 |
| Peak Enemy Bullets | 164.0 | 139.0 | -25.0 |
| Pickup Collect % | 78.6 | 77.3 | -1.3 |
| Avg Telemetry Size (KB) | 29.7 | 34.2 | +4.5 |
| Avg Replay Size (KB) | 132.4 | 12.5 | -119.9 |

## Difficulty × Profile Matrix

| Difficulty | Profile | Runs | Mean Score | Median Score | Clear % | Hits/Run | Open==0 | WallPin | Bombs/Run | Unfair % | NM/min | Downtime % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| arcade | arcade_player | 10 | 128386.9 | 134901.0 | 90.0 | 2.0 | 0 | 0 | 2.7 | 20.0 | 2.0 | 21.7 |
| arcade | expert | 10 | 147466.4 | 143735.5 | 100.0 | 0.7 | 0 | 0 | 2.1 | 0.0 | 1.0 | 20.8 |
| arcade | novice | 10 | 19208.0 | 19380.0 | 0.0 | 3.5 | 0 | 0 | 2.3 | 28.6 | 7.3 | 21.2 |
| arcade | oracle_probe | 10 | 150632.5 | 149205.0 | 100.0 | 0.0 | 0 | 0 | 2.0 | 0.0 | 1.1 | 15.6 |
| casual | arcade_player | 10 | 124231.5 | 122127.0 | 100.0 | 0.7 | 0 | 0 | 3.7 | 14.3 | 1.0 | 26.7 |
| casual | expert | 10 | 129380.6 | 125369.5 | 100.0 | 0.4 | 0 | 0 | 1.5 | 25.0 | 0.7 | 23.1 |
| casual | novice | 10 | 54073.4 | 28450.5 | 30.0 | 4.1 | 0 | 0 | 3.7 | 7.3 | 4.7 | 27.3 |
| casual | oracle_probe | 10 | 119171.5 | 123253.0 | 100.0 | 0.1 | 0 | 1 | 2.2 | 0.0 | 0.7 | 20.8 |
| veteran | arcade_player | 10 | 436973.4 | 499696.0 | 80.0 | 3.0 | 0 | 0 | 4.7 | 13.3 | 3.9 | 12.6 |
| veteran | expert | 10 | 498801.0 | 537517.5 | 90.0 | 2.6 | 0 | 0 | 3.5 | 15.4 | 3.8 | 10.5 |
| veteran | novice | 10 | 165534.0 | 64973.5 | 20.0 | 5.4 | 0 | 0 | 3.4 | 14.8 | 11.5 | 12.8 |
| veteran | oracle_probe | 10 | 550489.7 | 583661.0 | 100.0 | 0.2 | 0 | 0 | 3.0 | 50.0 | 2.8 | 8.8 |

## Stage Breakdown

| Difficulty | Stage | Downtime % | Hits | Deaths | Mean Dur (s) | Mean Score Delta |
|---|---:|---:|---:|---:|---:|---:|
| arcade | 1 | 15.8 | 48 | 10 | 91.7 | 51304.2 |
| arcade | 2 | 24.2 | 14 | 1 | 94.5 | 80158.9 |
| casual | 1 | 17.7 | 40 | 6 | 95.0 | 49581.1 |
| casual | 2 | 31.5 | 13 | 1 | 95.9 | 67215.5 |
| veteran | 1 | 9.3 | 67 | 9 | 91.2 | 192274.4 |
| veteran | 2 | 12.5 | 45 | 2 | 97.4 | 284742.1 |

## Lethality Attribution

| Archetype | Pattern | Bullet Kind | Phase | Hits | Shields | Open==0 | Unfair % | Spawn % | Kill % | Kill/Spawn Ratio | Mean Openness | Mean TTI (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| shield_carrier | fan_three | diamond | 1 | 59 | 3 | 0 | 13.6 | 8.0 | 26.0 | 3.23 | 0.558 | 0.020 |
| interceptor | aimed_volley | dart | 1 | 50 | 7 | 0 | 26.0 | 15.0 | 22.0 | 1.47 | 0.728 | 0.016 |
| bomber | radial_ring | plasma | 1 | 34 | 6 | 0 | 14.7 | 11.5 | 15.0 | 1.31 | 0.763 | 0.025 |
| sniper | telegraphed_beam | lance | 1 | 15 | 1 | 0 | 20.0 | 9.5 | 6.6 | 0.7 | 0.802 | 0.008 |
| scout | aimed_single | orb | 1 | 15 | 0 | 0 | 13.3 | 8.8 | 6.6 | 0.75 | 0.867 | 0.018 |
| mini_boss | alternating_lanes | torpedo | 2 | 10 | 0 | 0 | 0.0 | 1.0 | 4.4 | 4.28 | 0.733 | 0.026 |
| swarm_drone | sine | collision | 1 | 7 | 1 | 0 | 0.0 | 34.4 | 3.1 | 0.09 | 0.990 | 0.400 |
| mini_boss | alternating_lanes | torpedo | 1 | 5 | 2 | 0 | 40.0 | 1.0 | 2.2 | 2.14 | 0.702 | 0.034 |
| scout | straight | collision | 1 | 5 | 0 | 0 | 0.0 | 8.8 | 2.2 | 0.25 | 0.833 | - |
| mine_layer | diagonal_sweep | collision | 1 | 5 | 0 | 0 | 0.0 | 6.9 | 2.2 | 0.32 | 0.850 | - |
| stage_boss | rotating_spiral | plasma | 4 | 5 | 0 | 0 | 20.0 | 1.0 | 2.2 | 2.29 | 0.750 | 0.027 |
| elite_ace | spiral_alternating | star | 1 | 4 | 3 | 0 | 25.0 | 3.9 | 1.8 | 0.45 | 0.810 | 0.022 |
| stage_boss | rotating_spiral | lance | 3 | 3 | 0 | 0 | 0.0 | 1.0 | 1.3 | 1.37 | 0.833 | 0.011 |
| mini_boss | alternating_lanes | lance | 2 | 2 | 1 | 0 | 50.0 | 1.0 | 0.9 | 0.86 | 0.833 | 0.035 |
| stage_boss | rotating_spiral | lance | 4 | 2 | 0 | 0 | 0.0 | 1.0 | 0.9 | 0.92 | 0.834 | 0.025 |
| mine_layer | drop_mine | mine | 1 | 2 | 0 | 0 | 0.0 | 6.9 | 0.9 | 0.13 | 0.833 | 0.000 |
| stage_boss | rotating_spiral | plasma | 3 | 2 | 0 | 0 | 0.0 | 1.0 | 0.9 | 0.92 | 0.750 | 0.000 |
| bomber | drift_pause | collision | 1 | 1 | 0 | 0 | 0.0 | 11.5 | 0.4 | 0.04 | 0.750 | - |
| stage_boss | rotating_spiral | plasma | 2 | 1 | 0 | 0 | 0.0 | 1.0 | 0.4 | 0.46 | 0.917 | 0.038 |

## Enemy Lifecycle & TTK

| Archetype | Spawns | Kills | Escapes (Top/Bot) | Escape % | Mean TTK (s) | P90 TTK (s) |
|---|---:|---:|---:|---:|---:|---:|
| bomber | 2218 | 2088 | 83 (0/83) | 3.7 | 4.75 | 10.23 |
| elite_ace | 763 | 731 | 24 (24/0) | 3.1 | 3.87 | 7.1 |
| interceptor | 2898 | 2450 | 429 (429/0) | 14.8 | 1.77 | 3.55 |
| mine_layer | 1340 | 1275 | 40 (0/40) | 3.0 | 3.88 | 7.15 |
| mini_boss | 199 | 194 | 0 (0/0) | 0.0 | 9.43 | 21.43 |
| scout | 1702 | 1523 | 174 (0/174) | 10.2 | 2.14 | 4.22 |
| shield_carrier | 1554 | 1405 | 120 (120/0) | 7.7 | 3.99 | 7.53 |
| sniper | 1829 | 1811 | 0 (0/0) | 0.0 | 4.32 | 9.75 |
| stage_boss | 186 | 186 | 0 (0/0) | 0.0 | 15.31 | 30.74 |
| swarm_drone | 6646 | 5926 | 702 (0/702) | 10.6 | 1.56 | 3.12 |

## Weapon Kill Attribution

| Weapon | Kills | Share % |
|---|---:|---:|
| homing_missiles | 5863 | 33.3 |
| primary_laser | 4757 | 27.0 |
| spread_shot | 2100 | 11.9 |
| bomb | 1815 | 10.3 |
| rapid_pulse | 1606 | 9.1 |
| piercing_beam | 1448 | 8.2 |

## Spatial Heatmaps (6×8 playfield bins)

**Player Occupancy** (top = screen top, max=23480)
```
|            |
|            |
|..          |
|....        |
|............|
|............|
|..##@@@@##..|
|..::::::::..|
```

**Player Hits** (top = screen top, max=29)
```
|            |
|            |
|            |
|            |
|            |
|::++------::|
|--##@@##****|
|..--++--==..|
```

**Enemy Spawns** (top = screen top, max=4487)
```
|++##%%@@**==|
|            |
|            |
|            |
|            |
|            |
|            |
|            |
```

## Automated Tuning Flags

- OVER_LETHAL: `shield_carrier` / `fan_three` kill/spawn ratio is 3.23x (threshold 2.5x).
- UNFAIR_HIT_RISK: `interceptor` / `aimed_volley` (`dart`) has 26.0% unfair hits (13/50).
- OVER_LETHAL: `mini_boss` / `alternating_lanes` kill/spawn ratio is 4.28x (threshold 2.5x).
- UNFAIR_HIT_RISK: `mini_boss` / `alternating_lanes` (`torpedo`) has 40.0% unfair hits (2/5).
- UNFAIR_HIT_RISK: `elite_ace` / `spiral_alternating` (`star`) has 25.0% unfair hits (1/4).
- UNFAIR_HIT_RISK: `mini_boss` / `alternating_lanes` (`lance`) has 50.0% unfair hits (1/2).
