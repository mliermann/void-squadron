import { useMemo, useState } from 'react';
import { assetManifest, assetUrl } from '../data/projectData';
import { SpriteFrame } from './SpriteFrame';

const PACK_FILTERS = [
  { key: 'all', label: 'All Packs' },
  { key: 'player', label: 'Main Ship' },
  { key: 'klaed', label: "Kla'ed" },
  { key: 'nairan', label: 'Nairan' },
  { key: 'nautolan', label: 'Nautolan' },
  { key: 'environment', label: 'Environment' },
  { key: 'pickups', label: 'Pickups' },
] as const;

export function AssetsSection() {
  const [pack, setPack] = useState<string>('all');
  const [query, setQuery] = useState('');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return assetManifest.assets.filter((item) => {
      if (item.isPreview) return false;
      if (pack !== 'all' && item.packKey !== pack) return false;
      if (q && !item.sourceFile.toLowerCase().includes(q) && !item.category.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [pack, query]);

  return (
    <div className="space-y-8 pt-4">
      <div className="space-y-2 border-b border-slate-800 pb-6">
        <h2 className="text-3xl font-bold text-slate-50">Verified Asset &amp; CC0 License Audit</h2>
        <p className="text-sm text-slate-400 max-w-3xl">
          Source: <span className="text-slate-200">{assetManifest.collection}</span> · Author:{' '}
          <span className="text-slate-200">{assetManifest.author}</span> · License:{' '}
          <span className="text-emerald-400 font-semibold">{assetManifest.license}</span> (verified
          from every pack’s <span className="font-mono">Readme.txt</span>).
        </p>
      </div>

      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-1 p-1 bg-[#111827] border border-slate-800 rounded-md">
          {PACK_FILTERS.map((f) => (
            <button
              key={f.key}
              type="button"
              onClick={() => setPack(f.key)}
              className={`px-3 py-1.5 text-xs font-semibold rounded transition-colors cursor-pointer whitespace-nowrap shrink-0 ${
                pack === f.key
                  ? 'bg-slate-800 text-slate-50'
                  : 'text-slate-400 hover:text-slate-100'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>

        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Filter by filename or category..."
          className="px-3.5 py-2 text-sm bg-[#111827] border border-slate-800 rounded-md text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-cyan-600 lg:w-72"
        />
      </div>

      <div className="text-xs text-slate-400 font-mono tabular-nums">
        Showing {filtered.length} of {assetManifest.runtimePngs} runtime PNGs ({assetManifest.previewPngs} duplicate preview sheets excluded from runtime copies)
      </div>

      {filtered.length === 0 ? (
        <div className="bg-[#111827] border border-slate-800 rounded-lg p-12 text-center space-y-3">
          <p className="text-sm text-slate-300">No sprites match your current filter.</p>
          <button
            type="button"
            onClick={() => {
              setPack('all');
              setQuery('');
            }}
            className="px-4 py-2 text-xs font-semibold bg-slate-800 text-slate-100 rounded hover:bg-slate-700 cursor-pointer"
          >
            Reset Filters
          </button>
        </div>
      ) : (
        <div className="overflow-x-auto bg-[#111827] border border-slate-800 rounded-lg">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-3 px-4 font-semibold">Frame</th>
                <th className="py-3 px-4 font-semibold">Source File</th>
                <th className="py-3 px-4 font-semibold">Category</th>
                <th className="py-3 px-4 font-semibold text-right">Sheet</th>
                <th className="py-3 px-4 font-semibold text-right">Frames</th>
                <th className="py-3 px-4 font-semibold">SHA-256</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {filtered.slice(0, 60).map((a) => {
                const scale =
                  a.frameWidth > 180
                    ? 0.14
                    : a.frameWidth >= 96
                      ? 0.45
                      : a.frameWidth <= 32
                        ? 1.15
                        : 0.72;
                return (
                  <tr key={a.id} className="hover:bg-slate-900/50 transition-colors">
                    <td className="py-2 px-4">
                      {a.webPath && (
                        <div className="w-16 h-11 flex items-center justify-center bg-slate-950 border border-slate-800 rounded overflow-hidden">
                          <SpriteFrame
                            src={assetUrl(a.webPath)}
                            alt={a.sourceFile}
                            frameWidth={a.frameWidth}
                            frameHeight={a.frameHeight}
                            frameCount={a.frameCount}
                            scale={scale}
                          />
                        </div>
                      )}
                    </td>
                    <td className="py-2 px-4 font-mono text-slate-200 break-all">{a.sourceFile}</td>
                    <td className="py-2 px-4 text-slate-400">{a.category}</td>
                    <td className="py-2 px-4 text-right font-mono tabular-nums text-slate-300">
                      {a.width}×{a.height}
                    </td>
                    <td className="py-2 px-4 text-right font-mono tabular-nums text-slate-300">
                      {a.frameCount}
                    </td>
                    <td className="py-2 px-4 font-mono text-slate-500">
                      {a.sha256.slice(0, 12)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {filtered.length > 60 && (
            <div className="p-3 text-center text-xs text-slate-400 border-t border-slate-800">
              Showing first 60 of {filtered.length} matching sprites. Filter by pack or filename to narrow results.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
