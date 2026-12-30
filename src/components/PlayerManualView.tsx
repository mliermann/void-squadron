import { useEffect, useState } from 'react';
import { SpriteFrame } from './SpriteFrame';
import {
  assetUrl,
  contentBiomes,
  contentEnemies,
  contentWeapons,
  playerShipFrames,
  runtimeToWebPath,
} from '../data/projectData';

interface ScoreEntry {
  initials: string;
  score: number;
  stage: number;
  seed: number;
}

const STORAGE_KEY = 'void_squadron_manual_scores_v1';

const DEFAULT_SCORES: ScoreEntry[] = [
  { initials: 'VSP', score: 138476, stage: 2, seed: 1 },
  { initials: 'KLA', score: 98856, stage: 2, seed: 1987 },
  { initials: 'NRN', score: 48200, stage: 1, seed: 1989 },
];

export function PlayerManualView() {
  const [crtScanlines, setCrtScanlines] = useState(true);
  const [screenShake, setScreenShake] = useState(true);
  const [plainText, setPlainText] = useState(false);
  const [scores, setScores] = useState<ScoreEntry[]>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) return JSON.parse(raw) as ScoreEntry[];
    } catch {
      // ignore storage errors
    }
    return DEFAULT_SCORES;
  });
  const [initials, setInitials] = useState('ACE');
  const [scoreVal, setScoreVal] = useState('125000');
  const [stageVal, setStageVal] = useState('2');
  const [seedVal, setSeedVal] = useState('1987');

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(scores));
    } catch {
      // ignore storage errors
    }
  }, [scores]);

  const handleLogScore = (e: React.FormEvent) => {
    e.preventDefault();
    const numericScore = Math.max(0, Number.parseInt(scoreVal, 10) || 0);
    const numericStage = Math.max(1, Number.parseInt(stageVal, 10) || 1);
    const numericSeed = Number.parseInt(seedVal, 10) || 1987;
    const cleanInitials = (initials.trim() || 'ACE').slice(0, 3).toUpperCase();
    const next = [...scores, { initials: cleanInitials, score: numericScore, stage: numericStage, seed: numericSeed }]
      .sort((a, b) => b.score - a.score)
      .slice(0, 10);
    setScores(next);
  };

  return (
    <div className="space-y-6 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-4 bg-[#111827] border border-slate-800 rounded-lg p-4">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <a href="#manual-story" className="px-2.5 py-1 text-slate-300 hover:text-amber-400">01. Briefing</a>
          <a href="#manual-controls" className="px-2.5 py-1 text-slate-300 hover:text-amber-400">02. Controls</a>
          <a href="#manual-pickups" className="px-2.5 py-1 text-slate-300 hover:text-amber-400">03. Field Guide</a>
          <a href="#manual-dossiers" className="px-2.5 py-1 text-slate-300 hover:text-amber-400">04. Enemy Dossiers</a>
          <a href="#manual-scores" className="px-2.5 py-1 text-slate-300 hover:text-amber-400">05. High Scores</a>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setCrtScanlines((v) => !v)}
            className={`px-3 py-1.5 text-xs font-semibold rounded border transition-colors cursor-pointer whitespace-nowrap shrink-0 ${
              crtScanlines
                ? 'bg-cyan-700 border-cyan-600 text-slate-50'
                : 'bg-slate-900 border-slate-700 text-slate-400'
            }`}
          >
            CRT Scanlines: {crtScanlines ? 'ON' : 'OFF'}
          </button>
          <button
            type="button"
            onClick={() => setScreenShake((v) => !v)}
            className={`px-3 py-1.5 text-xs font-semibold rounded border transition-colors cursor-pointer whitespace-nowrap shrink-0 ${
              screenShake
                ? 'bg-amber-600 border-amber-500 text-slate-950'
                : 'bg-slate-900 border-slate-700 text-slate-400'
            }`}
          >
            Screen Shake: {screenShake ? 'ON' : 'OFF'}
          </button>
          <button
            type="button"
            onClick={() => setPlainText((v) => !v)}
            className={`px-3 py-1.5 text-xs font-semibold rounded border transition-colors cursor-pointer whitespace-nowrap shrink-0 ${
              plainText
                ? 'bg-slate-200 border-slate-100 text-slate-950'
                : 'bg-slate-900 border-slate-700 text-slate-400'
            }`}
          >
            {plainText ? 'Illustrated Edition' : 'Plain-Text Mode'}
          </button>
        </div>
      </div>

      {plainText ? (
        <article className="bg-[#111827] border border-slate-800 rounded-lg p-8 font-mono text-sm leading-relaxed text-slate-200 space-y-6 max-w-3xl">
          <h2 className="text-xl font-bold text-slate-50">VOID SQUADRON — Plain-Text Pilot Manual</h2>
          <p>
            Year 2187. Three hostile fleets — Kla’ed, Nairan, and Nautolan — hold the outer transit
            corridors. Pilot the Void Squadron interceptor upward across six rotating biomes, dodge
            weaving squadrons and cascading mine blasts, crack multi-phase Dreadnought flagships, and
            log your seed for repeatable score chasing across Casual, Arcade, or Veteran difficulty.
          </p>
          <section className="space-y-1">
            <h3 className="font-bold text-amber-400">Controls</h3>
            <p>Move: Arrow Keys / WASD / Mouse (Tab toggle or LMB drag) / Gamepad Stick</p>
            <p>Fire: Space / J / LMB (Autofire ON by default; F toggles)</p>
            <p>Evasive Roll / Bomb: Shift / K / Right-Click / Gamepad Shoulder</p>
            <p>Focus Slow Movement: Ctrl · Difficulty: ←/→ or 1-3 · Auto-Play: E · Debug Overlay: F3</p>
            <p>Pause: P / Escape · Mute: M</p>
          </section>
          <section className="space-y-1">
            <h3 className="font-bold text-cyan-400">Pickups (10 Data-Driven Items)</h3>
            {contentWeapons.map((w) => (
              <p key={w.id}>[{w.symbol}] {w.label}: {w.description}</p>
            ))}
          </section>
          <section className="space-y-1">
            <h3 className="font-bold text-fuchsia-400">Scoring, Recovery &amp; Mine Hazards</h3>
            <p>
              Extra lives unlock at difficulty-scaled thresholds (Casual: 75k+, Arcade: 100k / 250k / 500k / 850k,
              Veteran: 220k+; max 1 per stage) across kills, pickups, boss components, and stage bonuses, with live
              HUD 1UP targets and stereo space-synth stems adapting across calm, biome waves, and boss fights.
              Untriggered mines expire by fading harmlessly (40%), imploding (30%), or priming a
              telegraphed 84px blast (30%) that damages nearby ships and chains other mines.
            </p>
          </section>
        </article>
      ) : (
        <div
          className={`relative rounded-xl border-2 border-cyan-500/40 bg-[#050914] p-6 sm:p-10 space-y-14 overflow-hidden ${
            screenShake ? 'manual-shake-preview' : ''
          }`}
          style={{
            backgroundImage:
              'radial-gradient(rgba(148,163,184,0.28) 1px, transparent 1px), radial-gradient(rgba(56,189,248,0.2) 1px, transparent 1px)',
            backgroundSize: '42px 42px, 68px 68px',
            backgroundPosition: '0 0, 20px 30px',
          }}
        >
          {crtScanlines && (
            <div
              className="pointer-events-none absolute inset-0 crt-scanlines opacity-50 z-10"
              aria-hidden="true"
            />
          )}

          <header id="manual-story" className="relative z-20 text-center space-y-4 border-b border-amber-500/40 pb-10">
            <div className="text-xs font-mono text-amber-400 tracking-widest">
              Arcade Operator &amp; Pilot Field Manual · Edition 1987-Style
            </div>
            <h2 className="text-4xl sm:text-6xl font-bold tracking-tight text-cyan-300">
              Void Squadron
            </h2>
            <p className="text-sm sm:text-base text-fuchsia-300 max-w-2xl mx-auto leading-relaxed">
              Year 2187. Six frontier corridors lie under blockade by the Kla’ed Armada, Nairan
              Syndicate, and Nautolan Collective. Scramble your lone interceptor through planetary
              moons, distant galaxies, and tumbling asteroid clusters to pierce the Dreadnought heart
              of the Endless Void.
            </p>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 max-w-xl mx-auto pt-6">
              {playerShipFrames.map((f) => (
                <div
                  key={f.label}
                  className="bg-slate-950/90 border border-cyan-500/30 rounded-lg p-3 flex flex-col items-center gap-2"
                >
                  <SpriteFrame src={assetUrl(f.src)} alt={`Player ship ${f.label}`} frameWidth={48} frameHeight={48} scale={1.35} />
                  <span className="text-[11px] font-mono text-slate-300">{f.label}</span>
                </div>
              ))}
            </div>
          </header>

          <section id="manual-controls" className="relative z-20 space-y-5">
            <h3 className="text-2xl font-bold text-amber-400">Chapter 02. Cockpit Controls &amp; Rules</h3>
            <div className="grid gap-4 md:grid-cols-2">
              <div className="bg-slate-950/90 border border-slate-700/80 rounded-lg p-5 space-y-2.5 text-sm font-mono">
                <div className="flex justify-between border-b border-slate-800 pb-2">
                  <span className="text-cyan-300">Move Ship</span>
                  <span className="text-slate-100">Arrows / WASD / Mouse (Tab) / Pad</span>
                </div>
                <div className="flex justify-between border-b border-slate-800 pb-2">
                  <span className="text-cyan-300">Primary Fire</span>
                  <span className="text-slate-100">Space / J / LMB (Auto ON)</span>
                </div>
                <div className="flex justify-between border-b border-slate-800 pb-2">
                  <span className="text-cyan-300">Roll / Nova Bomb</span>
                  <span className="text-slate-100">Shift / K / RMB / Shoulder</span>
                </div>
                <div className="flex justify-between border-b border-slate-800 pb-2">
                  <span className="text-cyan-300">Focus / Auto-Play / Debug</span>
                  <span className="text-slate-100">Ctrl / E / F3</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-cyan-300">Difficulty / Pause / Mute</span>
                  <span className="text-slate-100">1-3 / P or Esc / M</span>
                </div>
              </div>
              <div className="bg-slate-950/90 border border-slate-700/80 rounded-lg p-5 space-y-2.5 text-sm text-slate-300 leading-relaxed">
                <p>
                  <strong className="text-amber-300">Fair Recovery &amp; Mines:</strong> An unshielded
                  hit grants 2.0 s invulnerability and loses at most one weapon tier (Tier 2 is spared
                  on Stage 1). Watch for flashing red 84 px blast rings when mines prime or chain-detonate!
                </p>
                <p>
                  <strong className="text-fuchsia-300">Dynamic Stage Flow:</strong> Empty sky clears
                  automatically advance the next wave. Face weaving scouts, strafing bombers, snipers,
                  battlecruisers, and multi-phase Dreadnoughts across six parallax biomes.
                </p>
                <p>
                  <strong className="text-cyan-300">Score, 1UP &amp; Space Synth:</strong> Rapid kills build
                  to an 8.0× multiplier. Track your next bonus ship on the HUD <span className="font-mono text-amber-300">1UP</span> gauge
                  across all score bonuses, while procedural stereo synthwave stems dynamically escalate
                  between corridors, mini-bosses, and flagship duels (M mutes).
                </p>
              </div>
            </div>
          </section>

          <section id="manual-pickups" className="relative z-20 space-y-5">
            <h3 className="text-2xl font-bold text-cyan-300">Chapter 03. Power-Up Field Guide</h3>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {contentWeapons.map((w) => (
                <div
                  key={w.id}
                  className="bg-slate-950/90 border border-cyan-500/30 rounded-lg p-4 flex items-center gap-3"
                >
                  <SpriteFrame
                    src={runtimeToWebPath(w.sprite)}
                    alt={`${w.label} pickup`}
                    frameWidth={32}
                    frameHeight={32}
                    frameCount={15}
                    scale={1.35}
                  />
                  <div className="min-w-0">
                    <div className="text-xs font-mono text-amber-300">[{w.symbol}] {w.label}</div>
                    <div className="text-xs text-slate-300 leading-snug mt-0.5">{w.description}</div>
                  </div>
                </div>
              ))}
            </div>
          </section>

          <section id="manual-dossiers" className="relative z-20 space-y-5">
            <h3 className="text-2xl font-bold text-fuchsia-300">Chapter 04. Threat &amp; Boss Intelligence Dossiers</h3>
            <div className="grid gap-4 md:grid-cols-2">
              {contentEnemies.slice(0, 10).map((e) => {
                const isBoss = e.id === 'mini_boss' || e.id === 'stage_boss';
                return (
                  <div
                    key={e.id}
                    className={`bg-slate-950/90 rounded-lg p-4 flex items-center gap-4 border ${
                      isBoss ? 'border-amber-500/60' : 'border-slate-700/70'
                    }`}
                  >
                    <SpriteFrame
                      src={runtimeToWebPath(e.factionSprites.klaed)}
                      alt={`${e.name} silhouette`}
                      frameWidth={isBoss ? 128 : 64}
                      frameHeight={isBoss ? 128 : 64}
                      scale={isBoss ? 0.56 : 0.85}
                    />
                    <div className="min-w-0 space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-slate-50">{e.name}</span>
                        <span className="text-xs font-mono text-amber-300 tabular-nums">{e.score} pts</span>
                      </div>
                      <div className="text-xs text-slate-400 font-mono">
                        HP {e.hp} · {e.movement} · {e.firePattern}
                      </div>
                      {isBoss && (
                        <div className="text-xs text-fuchsia-300">
                          {e.phases} phases · Destroy side turrets/components for +750 bonus each.
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 pt-2">
              {contentBiomes.map((b) => (
                <div
                  key={b.id}
                  className="rounded border border-slate-700/80 p-3 text-center"
                  style={{ background: `linear-gradient(160deg, ${b.palette.void}, ${b.palette.nebula})` }}
                >
                  <div className="text-xs font-bold text-slate-50">{b.name}</div>
                  <div className="text-[11px] font-mono text-slate-200 tabular-nums mt-0.5">{b.bpm} BPM</div>
                </div>
              ))}
            </div>
          </section>

          <section id="manual-scores" className="relative z-20 space-y-5">
            <h3 className="text-2xl font-bold text-amber-400">Chapter 05. High-Score Log Sheet</h3>
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="lg:col-span-7 bg-slate-950/90 border border-amber-500/40 rounded-lg overflow-hidden">
                <table className="w-full text-left font-mono text-xs sm:text-sm">
                  <thead className="border-b border-slate-800 text-amber-300">
                    <tr>
                      <th className="py-2.5 px-4">#</th>
                      <th className="py-2.5 px-4">Pilot</th>
                      <th className="py-2.5 px-4 text-right">Score</th>
                      <th className="py-2.5 px-4 text-right">Stage</th>
                      <th className="py-2.5 px-4 text-right">Seed</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80">
                    {scores.map((row, idx) => (
                      <tr key={`${row.initials}-${idx}`}>
                        <td className="py-2 px-4 text-slate-400 tabular-nums">{idx + 1}</td>
                        <td className="py-2 px-4 text-cyan-300 font-semibold">{row.initials}</td>
                        <td className="py-2 px-4 text-right text-slate-100 tabular-nums">
                          {row.score.toLocaleString()}
                        </td>
                        <td className="py-2 px-4 text-right text-slate-300 tabular-nums">{row.stage}</td>
                        <td className="py-2 px-4 text-right text-slate-400 tabular-nums">{row.seed}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <form
                onSubmit={handleLogScore}
                className="lg:col-span-5 bg-slate-950/90 border border-slate-700/80 rounded-lg p-5 space-y-3"
              >
                <div className="text-xs font-mono text-cyan-300">Record a local desktop run</div>
                <div className="grid grid-cols-2 gap-3">
                  <label className="text-xs text-slate-400 space-y-1">
                    <span>Initials</span>
                    <input
                      value={initials}
                      onChange={(e) => setInitials(e.target.value)}
                      maxLength={3}
                      className="w-full px-3 py-1.5 bg-slate-900 border border-slate-700 rounded text-slate-100 font-mono uppercase"
                    />
                  </label>
                  <label className="text-xs text-slate-400 space-y-1">
                    <span>Score</span>
                    <input
                      type="number"
                      value={scoreVal}
                      onChange={(e) => setScoreVal(e.target.value)}
                      className="w-full px-3 py-1.5 bg-slate-900 border border-slate-700 rounded text-slate-100 font-mono tabular-nums"
                    />
                  </label>
                  <label className="text-xs text-slate-400 space-y-1">
                    <span>Stage</span>
                    <input
                      type="number"
                      min={1}
                      value={stageVal}
                      onChange={(e) => setStageVal(e.target.value)}
                      className="w-full px-3 py-1.5 bg-slate-900 border border-slate-700 rounded text-slate-100 font-mono tabular-nums"
                    />
                  </label>
                  <label className="text-xs text-slate-400 space-y-1">
                    <span>Seed</span>
                    <input
                      type="number"
                      value={seedVal}
                      onChange={(e) => setSeedVal(e.target.value)}
                      className="w-full px-3 py-1.5 bg-slate-900 border border-slate-700 rounded text-slate-100 font-mono tabular-nums"
                    />
                  </label>
                </div>
                <button
                  type="submit"
                  className="w-full py-2 text-xs font-semibold bg-amber-600 text-slate-950 rounded hover:bg-amber-500 transition-colors cursor-pointer"
                >
                  Save to Manual Log
                </button>
              </form>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
