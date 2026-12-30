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
    codeStatus: 'Authored',
    verificationStatus: 'Content validator passed (199 PNGs)',
    summary: 'uv packaging targeting Python 3.12+ and Arcade 3.3.3, GitHub Actions CI, MIT license, and verified Foozle Void CC0 manifest with SHA-256 hashes.',
    deliverables: ['pyproject.toml & .python-version', '188 curated runtime PNGs copied', 'tools/validate_content.py passing'],
  },
  {
    id: 'p1',
    phase: 'Phase 1',
    title: 'Core Loop & Vertical Slice',
    codeStatus: 'Authored',
    verificationStatus: 'Pending local uv run pytest',
    summary: 'Fixed 60 Hz simulation decoupled from Arcade rendering, keyboard + gamepad adapters, autofire ON by default, and deterministic state hashing.',
    deliverables: ['480×720 logical playfield scaling', 'Swept segment-circle collisions', 'Roll/bomb i-frames & focus key'],
  },
  {
    id: 'p2',
    phase: 'Phase 2',
    title: 'Combat Depth & Boss Roster',
    codeStatus: 'Authored',
    verificationStatus: 'Pending local playtest & pytest',
    summary: 'Ten data-driven weapons and pickups with pity timer, ten enemy archetypes across Kla’ed, Nairan, and Nautolan fleets, and destructible boss components.',
    deliverables: ['8 declarative formations', 'Telegraphed attacks (≥ 0.6s warning)', 'Max 1-tier weapon loss on death'],
  },
  {
    id: 'p3',
    phase: 'Phase 3',
    title: 'Procedural Stages & Biomes',
    codeStatus: 'Authored',
    verificationStatus: 'Pending 100-seed property test',
    summary: 'Seeded StageDirector cycling six distinct biomes with bounded difficulty budgets, modifiers every fifth stage, and chunk-based parallax generation.',
    deliverables: ['4 independent RNG streams', 'No immediate biome repeats', 'Hard caps: 250 bullets / 80 enemies'],
  },
  {
    id: 'p4',
    phase: 'Phase 4',
    title: 'Procedural Audio & Music',
    codeStatus: 'Authored',
    verificationStatus: 'Pending local WAV listening test',
    summary: 'Offline NumPy synthesizer generating 44.1 kHz 16-bit PCM WAV SFX variations and seamless 8-bar space-synth stems across intensity states.',
    deliverables: ['9 SFX classes × 3 jittered takes', 'Calm / wave / mini-boss / boss stems', 'Silent fallback if audio unavailable'],
  },
  {
    id: 'p5',
    phase: 'Phase 5',
    title: 'Persistence, Docs & Retro Manual',
    codeStatus: 'Authored',
    verificationStatus: 'Web summary verified here',
    summary: 'Atomic versioned JSON saves with .bak backups, full documentation artifacts, CI matrix, and this interactive late-1980s Player Manual.',
    deliverables: ['platformdirs atomic high scores', 'Accessibility & audio settings', 'Plain-text + visual Player Manual'],
  },
];

export const playerShipFrames = [
  { label: 'Full Health', src: '/assets/void/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_full_health.png' },
  { label: 'Slight Damage', src: '/assets/void/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_slight_damage.png' },
  { label: 'Damaged', src: '/assets/void/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_damaged.png' },
  { label: 'Very Damaged', src: '/assets/void/player/main_ship_main_ship_-_bases_pngs_main_ship_-_base_-_very_damaged.png' },
];

export function runtimeToWebPath(runtimePath: string): string {
  return runtimePath.replace(/^sprites\//, '/assets/void/');
}

export const verificationCommands = [
  { label: 'Install dependencies', cmd: 'uv sync --extra dev' },
  { label: 'Launch desktop game', cmd: 'uv run void-squadron' },
  { label: 'Run headless smoke test', cmd: 'uv run void-squadron --headless --seed 1987 --smoke-frames 360' },
  { label: 'Generate offline audio cache', cmd: 'uv run void-squadron --generate-audio --seed 1987' },
  { label: 'Validate JSON schemas & sprites', cmd: 'uv run python tools/validate_content.py' },
  { label: 'Lint, format & type check', cmd: 'uv run ruff check src tests tools && uv run mypy' },
  { label: 'Run test suite with coverage', cmd: 'uv run pytest -m "not graphical" --cov' },
];
