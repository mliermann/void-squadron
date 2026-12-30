import { useState } from 'react';
import { SpriteFrame } from './SpriteFrame';
import {
  contentBiomes,
  contentEnemies,
  contentFormations,
  contentWeapons,
  runtimeToWebPath,
} from '../data/projectData';

type SystemsTab = 'weapons' | 'enemies' | 'formations' | 'biomes';

export function SystemsSection() {
  const [tab, setTab] = useState<SystemsTab>('weapons');
  const [faction, setFaction] = useState<'klaed' | 'nairan' | 'nautolan'>('klaed');

  return (
    <div className="space-y-8 pt-4">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-slate-800 pb-6">
        <div className="space-y-1.5">
          <h2 className="text-3xl font-bold text-slate-50">Declarative Game Systems</h2>
          <p className="text-sm text-slate-400">
            Rendered directly from validated JSON content definitions bundled with the Python
            package.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1 p-1 bg-[#111827] border border-slate-800 rounded-md">
          {([
            ['weapons', 'Weapons & Pickups'],
            ['enemies', 'Enemies & Bosses'],
            ['formations', 'Formations'],
            ['biomes', 'Biomes'],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTab(key)}
              className={`px-3 py-1.5 text-xs font-semibold rounded transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                tab === key
                  ? 'bg-slate-800 text-slate-50'
                  : 'text-slate-400 hover:text-slate-100'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {tab === 'weapons' && (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            {contentWeapons.map((item) => (
              <div
                key={item.id}
                className="bg-[#111827] border border-slate-800 rounded-lg p-5 flex items-start gap-4"
              >
                <div className="w-12 h-12 flex items-center justify-center bg-slate-950 border border-slate-800 rounded shrink-0">
                  <SpriteFrame
                    src={runtimeToWebPath(item.sprite)}
                    alt={`${item.label} pickup icon`}
                    frameWidth={32}
                    frameHeight={32}
                    frameCount={15}
                    scale={1.25}
                  />
                </div>
                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex items-baseline justify-between gap-2">
                    <h3 className="text-base font-semibold text-slate-100 truncate">
                      [{item.symbol}] {item.label}
                    </h3>
                    <span className="text-xs font-mono text-slate-400 tabular-nums shrink-0">
                      Tier {item.maxTier} · W{item.rarityWeight}
                    </span>
                  </div>
                  <p className="text-sm text-slate-400 leading-relaxed">{item.description}</p>
                  <div className="text-xs text-slate-500">
                    <span>{item.kind}</span>
                    <span className="mx-1.5" aria-hidden="true">·</span>
                    <span>Stacking: {item.stacking}</span>
                    {item.durationSeconds > 0 && (
                      <>
                        <span className="mx-1.5" aria-hidden="true">·</span>
                        <span className="font-mono tabular-nums">{item.durationSeconds}s duration</span>
                      </>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
          <div className="bg-[#111827] border border-slate-800 rounded-lg px-5 py-3.5 text-xs text-slate-400">
            <span className="font-semibold text-slate-200">Proximity Mine Lifecycle:</span>{' '}
            Untriggered mines resolve at end-of-timer into fade-out (40%), inward implosion particles (30%), or an 84px chain detonation (30%) that damages nearby hulls and triggers adjacent mines.
          </div>
        </div>
      )}

      {tab === 'enemies' && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
            <div className="flex items-center gap-2">
              <span>Inspect faction hull:</span>
              {(['klaed', 'nairan', 'nautolan'] as const).map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setFaction(f)}
                  className={`px-3 py-1 rounded font-semibold capitalize transition-colors cursor-pointer whitespace-nowrap shrink-0 ${
                    faction === f
                      ? 'bg-cyan-700 text-slate-50'
                      : 'bg-[#111827] border border-slate-800 text-slate-400 hover:text-slate-100'
                  }`}
                >
                  {f === 'klaed' ? "Kla'ed" : f}
                </button>
              ))}
            </div>
            <span className="text-slate-400">
              All 10 archetypes execute continuous 2D drift, flank, dive, or strafe steering on screen.
            </span>
          </div>

          <div className="overflow-x-auto bg-[#111827] border border-slate-800 rounded-lg">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-800 text-xs text-slate-400">
                <tr>
                  <th className="py-3 px-4 font-semibold">Sprite</th>
                  <th className="py-3 px-4 font-semibold">Archetype</th>
                  <th className="py-3 px-4 font-semibold text-right">HP</th>
                  <th className="py-3 px-4 font-semibold text-right">Score</th>
                  <th className="py-3 px-4 font-semibold text-right">Threat</th>
                  <th className="py-3 px-4 font-semibold">Movement</th>
                  <th className="py-3 px-4 font-semibold">Fire Pattern</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {contentEnemies.map((enemy) => {
                  const isLarge = enemy.id === 'mini_boss' || enemy.id === 'stage_boss';
                  const sprite = enemy.factionSprites[faction];
                  return (
                    <tr key={enemy.id} className="hover:bg-slate-900/50 transition-colors">
                      <td className="py-2.5 px-4">
                        <SpriteFrame
                          src={runtimeToWebPath(sprite)}
                          alt={`${faction} ${enemy.name} sprite`}
                          frameWidth={isLarge ? 128 : 64}
                          frameHeight={isLarge ? 128 : 64}
                          scale={isLarge ? 0.42 : 0.72}
                        />
                      </td>
                      <td className="py-2.5 px-4">
                        <div className="font-semibold text-slate-100">{enemy.name}</div>
                        {enemy.phases && enemy.phases > 1 && (
                          <div className="text-xs text-amber-400">{enemy.phases} phases · destructible parts</div>
                        )}
                      </td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-200">{enemy.hp}</td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-200">{enemy.score.toLocaleString()}</td>
                      <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-400">{enemy.threatCost}</td>
                      <td className="py-2.5 px-4 font-mono text-xs text-slate-300">{enemy.movement}</td>
                      <td className="py-2.5 px-4 font-mono text-xs text-cyan-300">{enemy.firePattern}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === 'formations' && (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          {contentFormations.map((f) => (
            <div key={f.id} className="bg-[#111827] border border-slate-800 rounded-lg p-5 space-y-3">
              <div className="space-y-0.5">
                <h3 className="text-base font-semibold text-slate-100">{f.name}</h3>
                <div className="text-xs font-mono text-slate-400 tabular-nums">
                  {f.slots.length} slots · Lead {f.minLeadSeconds}s
                </div>
              </div>
              <svg viewBox="-185 -16 370 156" className="w-full h-28 bg-slate-950 border border-slate-800/80 rounded">
                <line x1="0" y1="-16" x2="0" y2="140" stroke="#1e293b" strokeDasharray="3 3" />
                {f.slots.map((s, idx) => (
                  <g key={idx}>
                    <circle cx={s.xOffset} cy={s.yOffset + 12} r="8" fill="#0891b2" />
                    <text
                      x={s.xOffset}
                      y={s.yOffset + 15}
                      textAnchor="middle"
                      fontSize="8"
                      fill="#f8fafc"
                      fontFamily="JetBrains Mono, monospace"
                    >
                      {idx + 1}
                    </text>
                  </g>
                ))}
              </svg>
              <div className="text-xs text-slate-400 font-mono tabular-nums">
                Min dodge corridor: {f.minDodgeCorridorPx}px
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === 'biomes' && (
        <div className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {contentBiomes.map((b) => (
              <div key={b.id} className="bg-[#111827] border border-slate-800 rounded-lg overflow-hidden">
                <div
                  className="h-24 p-4 flex items-end justify-between border-b border-slate-800"
                  style={{
                    background: `linear-gradient(135deg, ${b.palette.void} 0%, ${b.palette.nebula} 100%)`,
                  }}
                >
                  <h3 className="text-lg font-bold text-slate-50">{b.name}</h3>
                  <span className="font-mono text-xs text-slate-200 tabular-nums">{b.bpm} BPM</span>
                </div>
                <div className="p-5 space-y-3 text-xs">
                  <div className="flex items-center justify-between text-slate-300">
                    <span>Musical scale</span>
                    <span className="font-mono capitalize">{b.scale}</span>
                  </div>
                  <div className="flex items-center justify-between text-slate-300">
                    <span>Parallax layers</span>
                    <span className="font-mono tabular-nums">{b.parallaxLayers}</span>
                  </div>
                  <div className="flex items-center justify-between text-slate-300">
                    <span>Asteroid density</span>
                    <span className="font-mono tabular-nums">{Math.round(b.asteroidDensity * 100)}%</span>
                  </div>
                  <div className="flex items-center gap-2 pt-2 border-t border-slate-800">
                    {Object.entries(b.palette).map(([k, hex]) => (
                      <div key={k} className="flex items-center gap-1.5">
                        <span
                          className="w-3.5 h-3.5 rounded-sm border border-slate-700"
                          style={{ backgroundColor: hex }}
                        />
                        <span className="font-mono text-[11px] text-slate-400">{k}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
          <div className="bg-[#111827] border border-slate-800 rounded-lg px-5 py-3.5 text-xs text-slate-400 space-y-1">
            <div>
              <span className="font-semibold text-slate-200">Decoupled BackgroundRenderer Architecture:</span>{' '}
              4-pass celestial compositor with horizontal parallax camera coupling, real-time planetary axial rotation, stage-clear hyperjump warp star streaking (72→480 px/s), and cosmic hazard ricochet sparks when player fire flies over foreground asteroid clusters.
            </div>
            <div className="text-slate-500 font-mono text-[11px]">
              Full technical breakdown, mathematical formulas, and SVG schematics documented in <span className="text-cyan-400">docs/STAGE_GENERATION.md</span>.
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
