import { useState } from 'react';
import { AssetsSection } from './components/AssetsSection';
import { DocViewerSection } from './components/DocViewerSection';
import { FlyerView } from './components/FlyerView';
import { OverviewSection } from './components/OverviewSection';
import { PlayerManualView } from './components/PlayerManualView';
import { RoadmapSection } from './components/RoadmapSection';
import { SystemsSection } from './components/SystemsSection';

type ViewKey = 'overview' | 'systems' | 'assets' | 'manual' | 'flyer' | 'roadmap' | 'docs';

const NAV_ITEMS: { key: ViewKey; label: string }[] = [
  { key: 'overview', label: 'Overview' },
  { key: 'systems', label: 'Systems' },
  { key: 'assets', label: 'Assets' },
  { key: 'manual', label: 'Manual' },
  { key: 'flyer', label: 'Game Flyer' },
  { key: 'roadmap', label: 'Roadmap' },
  { key: 'docs', label: 'Docs Viewer' },
];

export default function App() {
  const [view, setView] = useState<ViewKey>('overview');

  const navigate = (next: ViewKey) => {
    setView(next);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#0B111E] text-[#CBD5E1]">
      <header className="sticky top-0 z-40 bg-[#0B111E]/95 backdrop-blur border-b border-slate-800">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between gap-8">
          <button
            type="button"
            onClick={() => navigate('overview')}
            className="font-display text-lg font-bold tracking-tight text-slate-50 whitespace-nowrap shrink-0 cursor-pointer"
          >
            Void Squadron
          </button>

          <nav className="hidden md:flex items-center gap-6 text-sm font-medium">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.key}
                type="button"
                onClick={() => navigate(item.key)}
                className={`py-1 border-b-2 transition-colors whitespace-nowrap shrink-0 cursor-pointer ${
                  view === item.key
                    ? 'border-amber-500 text-slate-50'
                    : 'border-transparent text-slate-400 hover:text-slate-100'
                }`}
              >
                {item.label}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => navigate('flyer')}
              className="hidden sm:inline-block px-3 py-2 text-xs font-semibold text-cyan-300 border border-slate-700 rounded-md hover:border-cyan-600 hover:bg-slate-900 transition-colors whitespace-nowrap cursor-pointer"
            >
              Game Flyer
            </button>
            <button
              type="button"
              onClick={() => navigate('manual')}
              className="px-4 py-2 text-xs font-semibold bg-amber-600 text-slate-950 rounded-md hover:bg-amber-500 transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              Open Manual
            </button>
          </div>
        </div>

        <nav className="md:hidden border-t border-slate-800 px-4 py-2 flex items-center gap-2 overflow-x-auto">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => navigate(item.key)}
              className={`px-3 py-1 text-xs font-semibold rounded whitespace-nowrap shrink-0 cursor-pointer ${
                view === item.key ? 'bg-slate-800 text-slate-50' : 'text-slate-400'
              }`}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="flex-1 w-full max-w-6xl mx-auto px-6 py-8 pb-20">
        {view === 'overview' && (
          <OverviewSection
            onOpenManual={() => navigate('manual')}
            onOpenFlyer={() => navigate('flyer')}
            onSelectTab={(tab) => navigate(tab)}
          />
        )}
        {view === 'systems' && <SystemsSection />}
        {view === 'assets' && <AssetsSection />}
        {view === 'manual' && <PlayerManualView />}
        {view === 'flyer' && <FlyerView />}
        {view === 'roadmap' && <RoadmapSection />}
        {view === 'docs' && <DocViewerSection />}
      </main>

      <footer className="border-t border-slate-800 py-8 px-6">
        <div className="max-w-6xl mx-auto flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-xs text-slate-500">
          <div>
            Void Squadron · Code under MIT License · Artwork: Foozle Void CC0 (Baldur / Foozle)
          </div>
          <div className="font-mono tabular-nums">
            Python 3.12+ / Arcade 3.3.3 · 41 Headless Tests Passing · Exported in html/
          </div>
        </div>
      </footer>
    </div>
  );
}
