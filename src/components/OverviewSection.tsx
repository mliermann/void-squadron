import { CommandsList } from './CommandsList';
import { SpriteFrame } from './SpriteFrame';
import { assetManifest, contentBiomes, contentEnemies, contentFormations, contentWeapons, playerShipFrames } from '../data/projectData';

interface OverviewSectionProps {
  onOpenManual: () => void;
  onSelectTab: (tab: 'systems' | 'assets' | 'roadmap') => void;
}

export function OverviewSection({ onOpenManual, onSelectTab }: OverviewSectionProps) {
  return (
    <div className="space-y-16">
      <section className="grid gap-10 lg:grid-cols-12 items-stretch pt-4">
        <div className="lg:col-span-7 flex flex-col justify-center space-y-6">
          <div className="text-sm text-slate-400">
            <span>Native Python 3.12+ &amp; Arcade 3.3.3</span>
            <span className="mx-2 text-slate-600" aria-hidden="true">·</span>
            <span>CC0 Foozle Void Sprites</span>
            <span className="mx-2 text-slate-600" aria-hidden="true">·</span>
            <span>Content Hash {assetManifest.schemaVersion === 1 ? 'a7195604fc14dd03' : '—'}</span>
          </div>

          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight text-slate-50 leading-tight max-w-2xl">
            Void Squadron project state and engineering brief
          </h1>

          <p className="text-base text-slate-300 leading-relaxed max-w-2xl">
            An original late-1980s style vertical-scrolling space shooter engineered with a pure
            60 Hz headless simulation core, four independent deterministic RNG streams, offline NumPy
            audio synthesis, and 188 curated runtime PNG sprites verified from the uploaded Foozle
            Void collection.
          </p>

          <div className="flex flex-wrap items-center gap-4 pt-2">
            <button
              type="button"
              onClick={onOpenManual}
              className="px-5 py-2.5 text-sm font-semibold bg-amber-600 text-slate-950 rounded-md hover:bg-amber-500 transition-colors cursor-pointer whitespace-nowrap shrink-0"
            >
              Open Player Manual
            </button>
            <button
              type="button"
              onClick={() => onSelectTab('roadmap')}
              className="px-5 py-2.5 text-sm font-semibold text-slate-100 border border-slate-700 rounded-md hover:border-slate-500 hover:bg-slate-900 transition-colors cursor-pointer whitespace-nowrap shrink-0"
            >
              View Local Verification
            </button>
          </div>

          <p className="text-xs text-slate-400 max-w-xl leading-relaxed">
            Runtime notice: per project specification, the native Python/Arcade desktop app is not
            executed in this web workspace (container provides Python 3.11 without uv or OpenGL).
            Content schemas and all 188 sprite paths are verified on disk; Python tests and launch
            checks remain pending local desktop run.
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
                src={playerShipFrames[0].src}
                alt="Player ship base full health sprite"
                frameWidth={48}
                frameHeight={48}
                scale={2}
              />
              <span className="text-xs text-slate-400">Main Ship (48×48)</span>
            </div>
            <div className="flex flex-col items-center gap-2">
              <SpriteFrame
                src="/assets/void/klaed/kla_ed_base_pngs_kla_ed_-_dreadnought_-_base.png"
                alt="Kla'ed Dreadnought flagship boss sprite"
                frameWidth={128}
                frameHeight={128}
                scale={0.85}
              />
              <span className="text-xs text-slate-400">Kla’ed Dreadnought</span>
            </div>
            <div className="flex flex-col items-center gap-2">
              <SpriteFrame
                src="/assets/void/nairan/nairan_designs_-_base_pngs_nairan_-_battlecruiser_-_base.png"
                alt="Nairan Battlecruiser mini-boss sprite"
                frameWidth={128}
                frameHeight={128}
                scale={0.85}
              />
              <span className="text-xs text-slate-400">Nairan Battlecruiser</span>
            </div>
            <div className="flex flex-col items-center gap-2">
              <SpriteFrame
                src="/assets/void/nautolan/nautolan_designs_-_base_pngs_nautolan_ship_-_dreadnought_-_base.png"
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
          <div className="text-xs text-slate-400 mt-1">Enemy archetypes &amp; formations</div>
        </div>
        <div>
          <div className="text-3xl font-bold text-slate-50 font-mono tabular-nums">
            {contentWeapons.length} / {contentBiomes.length}
          </div>
          <div className="text-xs text-slate-400 mt-1">Weapons/pickups &amp; seeded biomes</div>
        </div>
        <div>
          <div className="text-3xl font-bold text-slate-50 font-mono tabular-nums">480×720</div>
          <div className="text-xs text-slate-400 mt-1">Logical playfield at 60 Hz fixed step</div>
        </div>
      </section>

      <section className="space-y-6">
        <div className="space-y-2">
          <h2 className="text-2xl font-bold text-slate-50">01. Decoupled Simulation Architecture</h2>
          <p className="text-sm text-slate-400 max-w-2xl">
            Core gameplay rules, collision math, stage scheduling, and RNG streams remain free of
            Arcade window dependencies so runs stay deterministic and headless-testable.
          </p>
        </div>

        <div className="bg-[#111827] border border-slate-800 rounded-lg p-6 overflow-x-auto">
          <pre className="font-mono text-xs leading-relaxed text-slate-300 tabular-nums whitespace-pre">
{`┌──────────────────────────────────────────────────────────────────────┐
│  app/window.py (Arcade 3.3.3)                                        │
│  480×720 scalable window · Keyboard + Gamepad · Nearest-neighbor     │
└───────────────────┬─────────────────────────────▲────────────────────┘
                    │ InputFrame (60 Hz)          │ Read-only state + EventQueue
                    ▼                             │
┌─────────────────────────────────────────────────┴────────────────────┐
│  core/state.py (Headless GameSimulation)                             │
│  Fixed dt = 1/60 (max 5 catch-up steps) · 4 labelled RNG streams     │
├──────────────────┬───────────────────┬───────────────────────────────┤
│ systems/         │ generation/       │ persistence/ & audio/         │
│ • Swept hitboxes │ • StageDirector   │ • Atomic JSON + .bak backups  │
│ • Weapon tiers   │ • 6 biome themes  │ • Offline NumPy 44.1 kHz WAV  │
│ • Pity drops     │ • Chunk parallax  │ • 9 SFX × 3 jitter takes      │
└──────────────────┴───────────────────┴───────────────────────────────┘`}
          </pre>
        </div>

        <div className="grid gap-6 md:grid-cols-3 pt-2">
          <div className="space-y-2">
            <h3 className="text-base font-semibold text-slate-100">Hard Performance Budgets</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              Simulation enforces caps of <span className="font-mono tabular-nums text-slate-200">250</span> enemy
              bullets, <span className="font-mono tabular-nums text-slate-200">160</span> player
              bullets, <span className="font-mono tabular-nums text-slate-200">80</span> active
              enemies, and <span className="font-mono tabular-nums text-slate-200">≥ 0.6s</span> warning
              lead time on telegraphed attacks.
            </p>
          </div>
          <div className="space-y-2">
            <h3 className="text-base font-semibold text-slate-100">Independent Seeded RNG</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              Master run seeds derive four isolated streams (<span className="font-mono text-slate-200">encounters</span>,{' '}
              <span className="font-mono text-slate-200">drops</span>,{' '}
              <span className="font-mono text-slate-200">background</span>,{' '}
              <span className="font-mono text-slate-200">audio</span>) so visual or music edits never
              alter combat patterns.
            </p>
          </div>
          <div className="space-y-2">
            <h3 className="text-base font-semibold text-slate-100">Confirmed Defaults</h3>
            <p className="text-sm text-slate-400 leading-relaxed">
              Autofire enabled by default (<span className="font-mono text-slate-200">F</span> toggles),
              gamepad support active alongside keyboard controls, toggleable CRT scanlines and
              screen shake, and at most one weapon tier lost on death.
            </p>
          </div>
        </div>
      </section>

      <section id="uv-commands" className="space-y-6">
        <div className="space-y-2">
          <h2 className="text-2xl font-bold text-slate-50">02. Local Desktop Commands (uv)</h2>
          <p className="text-sm text-slate-400 max-w-2xl">
            Run these on a Python 3.12+ workstation with{' '}
            <span className="font-mono text-slate-200">uv</span> installed to install dependencies,
            launch the game, run tests, generate audio, validate content, or build packages.
          </p>
        </div>

        <CommandsList showFilters />
      </section>
    </div>
  );
}
