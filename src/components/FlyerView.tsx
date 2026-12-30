import { useState } from 'react';
import { assetUrl } from '../data/projectData';
import gameFlyerRaw from '../../docs/GAME_FLYER.md?raw';

const CALLOUT_CARDS = [
  {
    title: 'WAVES UPON WAVES!',
    body: 'Scouting parties, deadly aces, bombers and swarms attack in ever-changing formations. Learn their patterns, find the opening and strike!',
    accent: 'text-cyan-300 border-cyan-500/35',
  },
  {
    title: 'POWER UP OR PERISH!',
    body: 'Grab spread cannons, rapid-fire lasers, homing missiles, shields and devastating emergency weapons. Every pickup brings you closer to victory.',
    accent: 'text-amber-300 border-amber-500/35',
  },
  {
    title: 'MEET THE MONSTERS!',
    body: 'Survive the mini-bosses, then face enormous multi-stage dreadnoughts with heavy armour, hidden weak points and screen-filling attacks.',
    accent: 'text-rose-300 border-rose-500/35',
  },
  {
    title: 'A NEW FRONTIER EVERY STAGE!',
    body: 'Race across glittering asteroid belts, haunted wreck fields, electric nebulae and uncharted alien skies. Procedural starfields and shifting battle zones make every run a new journey.',
    accent: 'text-emerald-300 border-emerald-500/35',
  },
  {
    title: 'THE ARCADE NEVER SLEEPS!',
    body: 'The deeper you fly, the tougher the opposition. Chase the high score, push your weapons to the limit and see how far one pilot can go.',
    accent: 'text-fuchsia-300 border-fuchsia-500/35',
  },
  {
    title: 'HEAR THE FUTURE!',
    body: 'Pulsing space-synth music and crackling laser effects drive the action, changing intensity as the battle escalates.',
    accent: 'text-indigo-300 border-indigo-500/35',
  },
] as const;

export function FlyerView() {
  const [showRaw, setShowRaw] = useState(false);

  return (
    <div className="space-y-6 pt-4">
      <div className="flex flex-wrap items-center justify-between gap-4 bg-[#111827] border border-slate-800 rounded-lg p-4">
        <div className="space-y-0.5">
          <div className="text-xs font-mono text-amber-400">DOCUMENT VIEWER // docs/GAME_FLYER.md</div>
          <div className="text-sm text-slate-300">
            Retro arcade promotional flyer showcase bundled with concept artwork and copy.
          </div>
        </div>

        <button
          type="button"
          onClick={() => setShowRaw((v) => !v)}
          className="px-3.5 py-1.5 text-xs font-semibold rounded border border-slate-700 bg-slate-900 text-slate-200 hover:border-slate-500 hover:bg-slate-800 transition-colors cursor-pointer whitespace-nowrap shrink-0"
        >
          {showRaw ? 'Formatted Showcase View' : 'View Markdown Source'}
        </button>
      </div>

      {showRaw ? (
        <div className="bg-[#111827] border border-slate-800 rounded-lg p-6 overflow-x-auto">
          <pre className="font-mono text-xs sm:text-sm leading-relaxed text-slate-200 whitespace-pre-wrap">
            {gameFlyerRaw}
          </pre>
        </div>
      ) : (
        <article className="relative rounded-xl border-2 border-amber-500/45 bg-[#060914] p-6 sm:p-10 space-y-10 overflow-hidden shadow-2xl">
          <header className="text-center space-y-4">
            <div className="flex justify-center">
              <img
                src={assetUrl('assets/flyer/game_logo.png')}
                alt="VOID SQUADRON logo"
                className="max-h-28 w-auto object-contain drop-shadow-[0_0_24px_rgba(245,158,11,0.35)]"
              />
            </div>
            <p className="font-mono text-xs sm:text-sm tracking-[0.25em] uppercase text-amber-300">
              THE LAST LINE OF DEFENCE IS YOU.
            </p>
          </header>

          <div className="grid gap-8 lg:grid-cols-12 items-center">
            <div className="lg:col-span-6">
              <div className="rounded-lg overflow-hidden border border-cyan-500/35 bg-slate-950">
                <img
                  src={assetUrl('assets/flyer/game_poster.png')}
                  alt="Void Squadron arcade poster: lone starfighter against alien armada"
                  className="w-full h-auto object-cover"
                />
              </div>
            </div>

            <div className="lg:col-span-6 space-y-5">
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-cyan-300 leading-snug">
                THE STARS ARE BURNING. THE FLEET IS GONE. YOUR WAR BEGINS NOW.
              </h2>

              <p className="text-sm sm:text-base font-semibold text-amber-200">
                A new breed of vertical-scrolling space combat is coming.
              </p>

              <p className="text-sm text-slate-300 leading-relaxed">
                The outer colonies have fallen silent. Beyond the crimson nebula, an alien armada is
                advancing through the frontier systems. Earth&apos;s battle fleet has been scattered,
                the defence grid lies in ruins, and one experimental starfighter remains between
                civilisation and oblivion.
              </p>

              <p className="text-sm font-semibold text-slate-100">
                You are the pilot. The odds are impossible. The firepower is not.
              </p>

              <p className="text-sm text-slate-300 leading-relaxed">
                Launch into a relentless arcade assault where enemy squadrons dive from the stars,
                interceptors close in from the flanks, and colossal warships blot out the heavens.
                Blast your way through formations of hostile fighters, dodge spiralling barrages,
                seize fallen technology and transform your lone craft into a devastating engine of
                destruction.
              </p>
            </div>
          </div>

          <section className="space-y-5 border-t border-slate-800 pt-8">
            <h3 className="text-xl sm:text-2xl font-bold text-center tracking-wide text-amber-400">
              THE BIGGEST BATTLE IN THE GALAXY NEVER ENDS!
            </h3>

            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {CALLOUT_CARDS.map((card) => (
                <div
                  key={card.title}
                  className={`bg-slate-950/90 border rounded-lg p-5 space-y-2 ${card.accent}`}
                >
                  <h4 className="text-sm font-bold tracking-wide text-slate-50">{card.title}</h4>
                  <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">{card.body}</p>
                </div>
              ))}
            </div>
          </section>

          <blockquote className="border-l-4 border-amber-500 bg-slate-950/80 px-6 py-4 rounded-r-lg space-y-1 max-w-2xl mx-auto">
            <p className="text-sm sm:text-base font-bold text-slate-50 tracking-wide">
              ONE SHIP. A THOUSAND ENEMIES. INFINITE SPACE.
            </p>
            <p className="text-base font-bold text-cyan-300">VOID SQUADRON</p>
            <p className="text-xs sm:text-sm italic text-amber-300">
              Your mission begins where the map ends.
            </p>
          </blockquote>

          <footer className="border-t border-slate-800 pt-6 space-y-3 text-xs text-slate-400">
            <div className="font-mono text-slate-200">
              ARCADE INTELLIGENCE // PREVIEW EDITION
            </div>
            <div className="font-mono text-slate-300">
              GENRE: Vertical-scrolling space shoot-&apos;em-up · MODE: Single-player · PLATFORM: Desktop · STATUS: In development
            </div>
            <p className="leading-relaxed italic text-slate-500">
              Concept showcase, not a claim of a released game. Original promotional artwork inspired
              by late-1980s arcade advertisements. Game art direction draws on Foozle&apos;s{' '}
              <a
                href="https://itch.io/c/2713136/void"
                target="_blank"
                rel="noreferrer"
                className="text-cyan-400 underline hover:text-cyan-300"
              >
                Void CC0 asset collection
              </a>
              , including its main ship, alien fleets, pickups and environment packs. Poster
              illustration is original concept artwork, not a screenshot or reproduction of the
              asset packs. Visual in this file was generated with Microsoft Copilot.
            </p>
          </footer>
        </article>
      )}
    </div>
  );
}
