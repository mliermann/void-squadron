import { CommandsList } from './CommandsList';
import { SpriteFrame } from './SpriteFrame';
import {
  CONTENT_HASH,
  assetManifest,
  assetUrl,
  contentBiomes,
  contentEnemies,
  contentFormations,
  contentWeapons,
  difficultyModes,
  playerShipFrames,
} from '../data/projectData';

interface OverviewSectionProps {
  onOpenManual: () => void;
  onOpenFlyer: () => void;
  onSelectTab: (tab: 'systems' | 'assets' | 'roadmap' | 'docs') => void;
}

export function OverviewSection({ onOpenManual, onOpenFlyer, onSelectTab }: OverviewSectionProps) {
  return (
    <div className="space-y-16">
      <section className="grid gap-10 lg:grid-cols-12 items-stretch pt-4">
        <div className="lg:col-span-7 flex flex-col justify-center space-y-6">
          <div className="text-sm text-slate-400">
            <span>Native Python 3.12+ &amp; Arcade 3.3.3</span>
            <span className="mx-2 text-slate-600" aria-hidden="true">·</span>
            <span>CC0 Foozle Void Sprites</span>
            <span className="mx-2 text-slate-600" aria-hidden="true">·</span>
            <span>Content Hash {CONTENT_HASH}</span>
          </div>

          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight text-slate-50 leading-tight max-w-2xl">
            Void Squadron project state and engineering brief
          </h1>

          <p className="text-base text-slate-300 leading-relaxed max-w-2xl">
            A late-1980s style vertical-scrolling space shooter engineered with a pure 60 Hz
            headless simulation core, four isolated RNG streams, four autopilot skill profiles with
            6 Hz telemetry &amp; RLE visual replay, three balanced difficulties with live 1UP score
            thresholds, cascading mine chain blasts, procedural 1980s space-synth music &amp; SFX,
            rich procedural starfields, and {assetManifest.runtimePngs} curated Foozle Void sprites.
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              type="button"
              onClick={onOpenManual}
              className="px-5 py-2.5 text-sm font-semibold bg-amber-600 text-slate-950 rounded-md hover:bg-amber-500 transition-colors cursor-pointer whitespace-nowrap shrink-0"
            >
              Open Player Manual
            </button>
            <button
              type="button"
              onClick={onOpenFlyer}
              className="px-5 py-2.5 text-sm font-semibold bg-cyan-700 text-slate-50 rounded-md hover:bg-cyan-600 transition-colors cursor-pointer whitespace-nowrap shrink-0"
            >
              View Game Flyer
            </button>
            <button
              type="button"
              onClick={() => onSelectTab('docs')}
              className="px-5 py-2.5 text-sm font-semibold bg-indigo-600 text-slate-50 rounded-md hover:bg-indigo-500 transition-colors cursor-pointer whitespace-nowrap shrink-0"
            >
              Docs Viewer
            </button>
            <button
              type="button"
              onClick={() => onSelectTab('roadmap')}
              className="px-5 py-2.5 text-sm font-semibold text-slate-100 border border-slate-700 rounded-md hover:border-slate-500 hover:bg-slate-900 transition-colors cursor-pointer whitespace-nowrap shrink-0"
            >
              Phases &amp; Commands
            </button>
          </div>

          <p className="text-xs text-slate-400 max-w-xl leading-relaxed">
            Verification status: content validator (hash <span className="font-mono text-slate-300">{CONTENT_HASH}</span>),
            headless simulation/sequencer test suite (44 tests total), and 120-run batch balance sweeps pass in Python.
            OpenGL window rendering, live stereo space-synth playback, and human reference sessions run on a local
            desktop via <span className="font-mono text-slate-300">uv run void-squadron</span>.
          </p>
        </div>

        <div className="lg:col-span-5 bg-[#111827] border border-slate-800 rounded-lg p-6 flex flex-col justify-between gap-6">
          <div className="flex items-center justify-between text-xs text-slate-400 border-b border-slate-800 pb-3">
            <span>Verified Sprite Plates</span>
            <span className="font-mono tabular-nums">1:1 Nearest-Neighbor</span>
          </div>

          <div className="grid grid-cols-2 gap-4 items-center justify-items-center py-2">
            <div className="flex flex-col items-center gap-2">
              <SpriteFrame
                src={assetUrl(playerShipFrames[0].src)}
                alt="Player ship base full health sprite"
                frameWidth={48}
                frameHeight={48}
                scale={2}
              />
              <span className="text-xs text-slate-400">Main Ship (48×48)</span>
            </div>
            <div className="flex flex-col items-center gap-2">
              <SpriteFrame
                src={assetUrl('assets/void/klaed/kla_ed_base_pngs_kla_ed_-_dreadnought_-_base.png')}
                alt="Kla'ed Dreadnought flagship boss sprite"
                frameWidth={128}
                frameHeight={128}
                scale={0.85}
              />
              <span className="text-xs text-slate-400">Kla’ed Dreadnought</span>
            </div>
            <div className="flex flex-col items-center gap-2">
              <SpriteFrame
                src={assetUrl('assets/void/nairan/nairan_designs_-_base_pngs_nairan_-_battlecruiser_-_base.png')}
                alt="Nairan Battlecruiser mini-boss sprite"
                frameWidth={128}
                frameHeight={128}
                scale={0.85}
              />
              <span className="text-xs text-slate-400">Nairan Battlecruiser</span>
            </div>
            <div className="flex flex-col items-center gap-2">
              <SpriteFrame
                src={assetUrl('assets/void/nautolan/nautolan_designs_-_base_pngs_nautolan_ship_-_dreadnought_-_base.png')}
                alt="Nautolan Dreadnought flagship boss sprite"
                frameWidth={128}
                frameHeight={128}
                scale={0.85}
              />
              <span className="text-xs text-slate-400">Nautolan Dreadnought</span>
            </div>
          </div>

          <button
            type="button"
            onClick={() => onSelectTab('assets')}
            className="w-full py-2 text-xs font-semibold text-cyan-400 border border-slate-800 rounded-md hover:border-cyan-700 hover:bg-slate-900/70 transition-colors cursor-pointer"
          >
            Inspect All {assetManifest.runtimePngs} Runtime Sprites
          </button>
        </div>
      </section>

      <section className="grid grid-cols-2 lg:grid-cols-4 gap-4 border-y border-slate-800 py-8">
        <div>
          <div className="text-3xl font-bold text-slate-50 font-mono tabular-nums">
            {assetManifest.runtimePngs}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            Curated CC0 PNGs ({assetManifest.totalSourcePngs} source audited)
          </div>
        </div>
        <div>
          <div className="text-3xl font-bold text-slate-50 font-mono tabular-nums">
            {contentEnemies.length} / {contentFormations.length}
          </div>
          <div className="text-xs text-slate-400 mt-1">Moving enemy types &amp; formations</div>
        </div>
        <div>
          <div className="text-3xl font-bold text-slate-50 font-mono tabular-nums">
            {contentWeapons.length} / {contentBiomes.length}
          </div>
          <div className="text-xs text-slate-400 mt-1">Weapons/pickups &amp; seeded biomes</div>
        </div>
        <div>
          <div className="text-3xl font-bold text-slate-50 font-mono tabular-nums">44 / 120</div>
          <div className="text-xs text-slate-400 mt-1">Python test suite / batch telemetry runs</div>
        </div>
      </section>

      <section className="space-y-6">
        <div className="space-y-2">
          <h2 className="text-2xl font-bold text-slate-50">01. Decoupled Simulation &amp; Telemetry Architecture</h2>
          <p className="text-sm text-slate-400 max-w-2xl">
            Core gameplay rules, autopilot profiles, collision math, stage scheduling, and RNG streams
            remain free of Arcade window dependencies so desktop play, headless sweeps, and visual
            replays stay bit-exact.
          </p>
        </div>

        <div className="bg-[#111827] border border-slate-800 rounded-lg p-6 overflow-x-auto">
          <pre className="font-mono text-xs leading-relaxed text-slate-300 tabular-nums whitespace-pre">
{`┌──────────────────────────────────────────────────────────────────────┐
│  app/window.py (Arcade 3.3.3)                                        │
│  480×720 window · KB/Mouse/Gamepad · Replay [F3] Debug · E Auto-Play │
└───────────────────┬─────────────────────────────▲────────────────────┘
                    │ InputFrame (60 Hz)          │ Read-only state + EventQueue
                    ▼                             │
┌─────────────────────────────────────────────────┴────────────────────┐
│  core/state.py (Headless GameSimulation) & core/telemetry.py         │
│  Fixed dt = 1/60 · Dynamic wave advance · Mine fade/implode/chain    │
│  6 Hz .telemetry.jsonl.gz · RLE .replay.json.gz · 4 RNG streams      │
├──────────────────┬───────────────────┬───────────────────────────────┤
│ systems/         │ generation/       │ tools/ & persistence/         │
│ • 4 AI profiles  │ • StageDirector   │ • analyze_runs.py (--diff)    │
│ • Swept hitboxes │ • Moons/Galaxies  │ • Per-difficulty top-30 JSON  │
│ • Weapon balance │ • Rock clusters   │ • Offline NumPy 44.1 kHz WAV  │
└──────────────────┴───────────────────┴───────────────────────────────┘`}
          </pre>
        </div>

        <div className="grid gap-6 md:grid-cols-3 pt-2">
          <div className="space-y-2">
            <h3 className="text-base font-semibold text-slate-100">Hard Fairness &amp; Caps</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              Enforces <span className="font-mono tabular-nums text-slate-200">250</span> enemy
              bullets, <span className="font-mono tabular-nums text-slate-200">160</span> player
              bullets, <span className="font-mono tabular-nums text-slate-200">80</span> active
              enemies, <span className="font-mono tabular-nums text-slate-200">≥ 0.6s</span> beam
              telegraphs, <span className="font-mono tabular-nums text-slate-200">0</span> zero-openness
              hits across 120 runs, and 0.45s mine prime rings.
            </p>
          </div>
          <div className="space-y-2">
            <h3 className="text-base font-semibold text-slate-100">Combat, Audio &amp; Extra-Life Polish</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              Live stereo 1980s space-synth stems shift across calm, 6 biome-keyed wave themes,
              mini-boss, and flagship battles. Every score path checks difficulty-scaled 1UP
              thresholds with HUD <span className="font-mono text-slate-200">1UP</span> targets, chime
              SFX &amp; banners, alongside moving enemies, cascading 84px mine blasts, and 3D worlds.
            </p>
          </div>
          <div className="space-y-2">
            <h3 className="text-base font-semibold text-slate-100">Three Distinct Difficulty Curves</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              {difficultyModes.map((d) => `${d.label}: ${d.summary}`).join(' ')}
            </p>
          </div>
        </div>
      </section>

      <section id="uv-commands" className="space-y-6">
        <div className="space-y-2">
          <h2 className="text-2xl font-bold text-slate-50">02. Local Desktop Commands (uv &amp; npm)</h2>
          <p className="text-sm text-slate-400 max-w-2xl">
            Run these on a Python 3.12+ workstation with{' '}
            <span className="font-mono text-slate-200">uv</span> installed to play, record/replay runs,
            sweep balance telemetry, validate content, or refresh the{' '}
            <span className="font-mono text-slate-200">html/</span> export.
          </p>
        </div>

        <CommandsList showFilters />
      </section>
    </div>
  );
}
