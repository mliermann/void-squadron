import weaponsJson from '../void_squadron/content/weapons.json';
import enemiesJson from '../void_squadron/content/enemies.json';
import formationsJson from '../void_squadron/content/formations.json';
import biomesJson from '../void_squadron/content/biomes.json';
import manifestJson from './assetManifest.json';

export const contentWeapons = weaponsJson.items;
export const contentEnemies = enemiesJson.archetypes;
export const contentFormations = formationsJson.formations;
export const contentBiomes = biomesJson.biomes;
export const assetManifest = manifestJson;

export const CONTENT_HASH = '3dd86221a3620cd4';

export function assetUrl(pathFromRoot: string): string {
  const base = import.meta.env.BASE_URL || '/';
  const normalizedBase = base.endsWith('/') ? base : `${base}/`;
  const clean = pathFromRoot.replace(/^\/+/, '');
  return `${normalizedBase}${clean}`;
}

export function runtimeToWebPath(runtimePath: string): string {
  return assetUrl(runtimePath.replace(/^sprites\//, 'assets/void/'));
}

export interface RoadmapPhase {
  id: string;
  phase: string;
  title: string;
  codeStatus: 'Authored' | 'Verified';
  verificationStatus: string;
  summary: string;
  deliverables: string[];
}

export const roadmapPhases: RoadmapPhase[] = [
  {
    id: 'p0',
    phase: 'Phase 0',
    title: 'Repository & Asset Audit',
    codeStatus: 'Verified',
    verificationStatus: 'Content & manifest validator passed (199 PNGs)',
    summary: 'uv packaging targeting Python 3.12+ and Arcade 3.3.3, GitHub Actions CI, MIT license, and verified Foozle Void CC0 manifest with SHA-256 hashes.',
    deliverables: ['pyproject.toml & .python-version', '186 curated runtime PNGs (2 planet sheets retired)', 'tools/validate_content.py passing'],
  },
  {
    id: 'p1',
    phase: 'Phase 1',
    title: 'Core Loop & Vertical Slice',
    codeStatus: 'Verified',
    verificationStatus: 'Headless sim & unit/integration tests passing (44 checks)',
    summary: 'Fixed 60 Hz simulation decoupled from Arcade rendering, keyboard, mouse-drag/aim, and gamepad adapters, autofire ON by default, and deterministic state hashing.',
    deliverables: ['480×720 logical playfield scaling', 'Swept segment-circle collisions', 'Roll/bomb i-frames & focus precision'],
  },
  {
    id: 'p2',
    phase: 'Phase 2',
    title: 'Combat Depth, Enemies & Mines',
    codeStatus: 'Verified',
    verificationStatus: 'All 10 archetypes moving cleanly; mine chain tests passing',
    summary: 'Ten pickups with swarm-adjusted pity drops, Casual/Arcade/Veteran balancing, continuous 2D movement on every enemy, boss phase armor, and untriggered mine fade/implosion/chain-blast lifecycles.',
    deliverables: ['10 enemy archetypes + 8 formations', '40%/30%/30% mine fade/implode/chain blast', 'Max 1-tier loss (Tier 2 shielded Stage 1)'],
  },
  {
    id: 'p3',
    phase: 'Phase 3',
    title: 'Procedural Stages & Starfields',
    codeStatus: 'Verified',
    verificationStatus: 'Chunk & property tests passing across 120+ chunks',
    summary: 'Seeded StageDirector cycling six biomes with smooth boss patrols, procedural 3D terrestrial planets (48–144px, median 72px) with 0–2 moons, nebulae & galaxies, and 2–4 rock asteroid clusters.',
    deliverables: ['4 independent RNG streams', 'Procedural terrestrial globes + moons', 'Hard caps: 250 bullets / 80 enemies'],
  },
  {
    id: 'p4',
    phase: 'Phase 4',
    title: 'Procedural Audio & Music',
    codeStatus: 'Verified',
    verificationStatus: 'Sequencer/cache specs verified; live stereo stems wired in window.py',
    summary: 'Offline NumPy synthesizer generating 44.1 kHz 16-bit PCM WAV SFX variations (including 1-UP chime) and seamless stereo 8-bar 1980s space-synth stems across calm, 6 biome-keyed wave tracks, mini-boss, and boss intensities.',
    deliverables: ['10 SFX classes × 3 takes + 1-UP chime', 'Stereo calm / 6 biome waves / mini-boss / boss stems', 'Dynamic playback, pause ducking & M mute'],
  },
  {
    id: 'p5',
    phase: 'Phase 5',
    title: 'Persistence, Docs & Flyer Showcase',
    codeStatus: 'Verified',
    verificationStatus: 'Web overview, Manual, Flyer & html/ copy built',
    summary: 'Atomic JSON saves with .bak backups and per-difficulty top-30 leaderboards, documentation suite including GAME_FLYER.md, and this interactive overview + html/ export.',
    deliverables: ['Per-difficulty high scores (top 30)', 'In-app Flyer viewer (docs/GAME_FLYER.md)', 'Self-contained html/ overview copy'],
  },
  {
    id: 'p6',
    phase: 'Phase 6',
    title: 'Autopilot, Telemetry & Balance Sweeps',
    codeStatus: 'Verified',
    verificationStatus: '120-run batch sweeps (v1→v3) & F3 replay verified',
    summary: 'Four autopilot profiles powering attract mode, E-key Auto-Play, RLE visual replays with [F3] threat overlay, 6 Hz gzipped telemetry, and tools/analyze_runs.py.',
    deliverables: ['novice / arcade_player / expert / oracle_probe', '.telemetry.jsonl.gz + .replay.json.gz', '0 open==0 hits across 120-run v3 sweep'],
  },
];

export const difficultyModes = [
  {
    id: 'casual',
    label: 'Casual',
    summary: '4 lives, 3 bombs, slower enemy shots (0.76×), lower HP (0.78×), gentler early extra-life thresholds.',
  },
  {
    id: 'arcade',
    label: 'Arcade',
    summary: '3 lives, 2 bombs, 1.00× baseline speed & cooldowns, extra lives at 100k / 250k / 500k / 850k (max 1 per stage).',
  },
  {
    id: 'veteran',
    label: 'Veteran',
    summary: 'Faster shots (1.28×), shorter cooldowns (0.75×), flanking swarm bursts, tougher bosses, 220k+ extra-life climb.',
  },
] as const;

export const playerShipFrames = [
  { label: 'Full Health', src: 'assets/void/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_full_health.png' },
  { label: 'Slight Damage', src: 'assets/void/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_slight_damage.png' },
  { label: 'Damaged', src: 'assets/void/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_damaged.png' },
  { label: 'Very Damaged', src: 'assets/void/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_very_damaged.png' },
];

export interface CommandEntry {
  category: 'Run' | 'Test & Lint' | 'Tools & Build';
  label: string;
  cmd: string;
  note?: string;
}

export const verificationCommands: CommandEntry[] = [
  {
    category: 'Tools & Build',
    label: 'Install dependencies',
    cmd: 'uv sync --extra dev',
    note: 'Creates the virtual environment and installs Arcade 3.3.3, NumPy, Pillow, and dev tools.',
  },
  {
    category: 'Run',
    label: 'Launch desktop game',
    cmd: 'uv run void-squadron',
    note: 'Opens the 480×720 resizable Arcade window (←/→ difficulty, E Auto-Play, F3 live debug overlay).',
  },
  {
    category: 'Run',
    label: 'Launch with seed, difficulty & recording',
    cmd: 'uv run void-squadron --seed 1987 --difficulty veteran --record recordings_human',
    note: 'Supports casual, arcade, or veteran presets and saves .telemetry.jsonl.gz + .replay.json.gz.',
  },
  {
    category: 'Run',
    label: 'Visual replay playback',
    cmd: 'uv run void-squadron --replay recordings/arcade_oracle_probe_s1.replay.json.gz',
    note: 'Plays back any recorded run deterministically with [P] pause, [.] single-step, [-/+] speed, and [F3] threat lanes.',
  },
  {
    category: 'Run',
    label: 'Run headless batch balance sweep',
    cmd: 'uv run void-squadron --batch 10 --seed-start 1 --max-stages 2 --difficulties casual,arcade,veteran --profiles novice,arcade_player,expert,oracle_probe --record recordings',
    note: 'Executes 120 parallel headless simulations and writes gzipped telemetry + RLE replay files.',
  },
  {
    category: 'Tools & Build',
    label: 'Analyze & diff recorded sweeps',
    cmd: 'uv run python tools/analyze_runs.py --input recordings_v3 --diff recordings_v2 --format markdown --out docs/BALANCE_DIFF_V3.md',
    note: 'Generates lethality attribution, boss TTK, weapon damage share, spatial heatmaps, and baseline-vs-candidate diffs.',
  },
  {
    category: 'Tools & Build',
    label: 'Generate offline audio cache',
    cmd: 'uv run void-squadron --generate-audio --seed 1987',
    note: 'Synthesizes 44.1 kHz 16-bit PCM WAV SFX variations and music stems.',
  },
  {
    category: 'Tools & Build',
    label: 'Validate JSON schemas & sprites',
    cmd: 'uv run python tools/validate_content.py',
    note: 'Verifies weapons, enemies, formations, biomes, and all 186 sprite files (hash 3dd86221a3620cd4).',
  },
  {
    category: 'Test & Lint',
    label: 'Run test suite with coverage',
    cmd: 'uv run pytest -m "not graphical" --cov',
    note: 'Runs unit, property (100 seeds), audio sequencer/cache, autopilot/recorder, and persistence tests (44 tests total).',
  },
  {
    category: 'Test & Lint',
    label: 'Lint & format check (Ruff)',
    cmd: 'uv run ruff check src tests tools && uv run ruff format --check src tests tools',
    note: 'Checks style, imports, and formatting across Python source, tests, and tools.',
  },
  {
    category: 'Test & Lint',
    label: 'Static type check (mypy)',
    cmd: 'uv run mypy',
    note: 'Runs strict typing checks across the void_squadron package.',
  },
  {
    category: 'Tools & Build',
    label: 'Build desktop package & web overview',
    cmd: 'uv build && npm run build:html',
    note: 'Builds the Python wheel/sdist and refreshes the standalone web overview copy inside html/.',
  },
];

