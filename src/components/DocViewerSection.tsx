import { useEffect, useState } from 'react';
import { marked } from 'marked';

interface DocItem {
  filename: string;
  title: string;
  category: 'Core Specs' | 'Analysis & Balance' | 'Guides & Manual';
  description: string;
}

const DOC_ITEMS: DocItem[] = [
  { filename: 'ARCHITECTURE.md', title: 'Architecture', category: 'Core Specs', description: 'Module separation, architecture overview, and telemetry budgets.' },
  { filename: 'CODE_GUIDE.md', title: 'Code Guide', category: 'Guides & Manual', description: 'Task-oriented onboarding guide and common workflow recipes.' },
  { filename: 'CODE_REFERENCE.md', title: 'Code Reference', category: 'Core Specs', description: 'Complete technical reference for core modules, classes, and subsystems.' },
  { filename: 'STAGE_GENERATION.md', title: 'Stage & Background Generation', category: 'Core Specs', description: 'Chunk mathematics, biome catalogue, and starfield rendering.' },
  { filename: 'PLAYER_MANUAL.md', title: 'Player Manual', category: 'Guides & Manual', description: 'Pilot briefing, control schema, weapon specs, and enemy dossiers.' },
  { filename: 'GAME_FLYER.md', title: 'Game Flyer', category: 'Guides & Manual', description: 'Arcade cabinet poster and feature showcase.' },
  { filename: 'DESIGN_IMPLEMENTATION.md', title: 'Design & Implementation', category: 'Core Specs', description: 'Arcade 3.3.3 UI polish, color constants, and scaling specification.' },
  { filename: 'ROADMAP.md', title: 'Roadmap', category: 'Guides & Manual', description: 'Phase-by-phase development history and verification status.' },
  { filename: 'GAMEPLAY_IMPROVEMENTS.md', title: 'Gameplay Improvements', category: 'Analysis & Balance', description: 'Mines, boss movement, and stage item enhancements.' },
  { filename: 'AUTOPLAY_ANALYSIS.md', title: 'Autoplay Analysis', category: 'Analysis & Balance', description: 'Autonomous agent sweeps and balance metrics.' },
  { filename: 'BALANCE_ANALYSIS_120.md', title: 'Balance Analysis (120 Runs)', category: 'Analysis & Balance', description: 'Batch simulation sweep results across difficulty tiers.' },
  { filename: 'BALANCE_DIFF_V2.md', title: 'Balance Diff V2', category: 'Analysis & Balance', description: 'Comparative balancing analysis between v1 and v2.' },
  { filename: 'BALANCE_DIFF_V3.md', title: 'Balance Diff V3', category: 'Analysis & Balance', description: 'Final telemetry diff report verifying zero unfair deaths.' },
  { filename: 'ASSET_LICENSES.md', title: 'Asset Licenses', category: 'Guides & Manual', description: 'CC0 attributions for Foozle Void sprites and audio assets.' },
];

export function DocViewerSection() {
  const [selectedDoc, setSelectedDoc] = useState<string>('ARCHITECTURE.md');
  const [content, setContent] = useState<string>('Loading document...');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [viewMode, setViewMode] = useState<'preview' | 'raw'>('preview');
  const [copied, setCopied] = useState<boolean>(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    const docPath = `docs/${selectedDoc}`;
    fetch(docPath)
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load ${selectedDoc} (${res.status})`);
        return res.text();
      })
      .then((text) => {
        if (!active) return;
        setContent(text);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unknown error loading document');
        setContent('');
        setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedDoc]);

  const handleCopy = () => {
    navigator.clipboard.writeText(content).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const filteredDocs = DOC_ITEMS.filter(
    (d) =>
      d.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      d.filename.toLowerCase().includes(searchQuery.toLowerCase()) ||
      d.description.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const categories: ('Core Specs' | 'Guides & Manual' | 'Analysis & Balance')[] = [
    'Core Specs',
    'Guides & Manual',
    'Analysis & Balance',
  ];

  // Configure marked for safe line breaks and headers
  marked.setOptions({
    gfm: true,
    breaks: true,
  });

  const parsedHtml = marked.parse(content) as string;

  return (
    <div className="space-y-6 pt-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-[#111827] border border-slate-800 rounded-lg p-5">
        <div>
          <h2 className="text-xl font-bold text-slate-50 tracking-tight">Project Documentation Viewer</h2>
          <p className="text-xs text-slate-400 mt-1">
            Browse and inspect all architectural specs, code guides, balancing analysis, and manuals from the <code className="text-amber-400">docs/</code> directory with rendered Markdown preview and diagrams.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <input
            type="text"
            placeholder="Search documents..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="px-3 py-1.5 text-xs bg-slate-900 border border-slate-700 rounded-md text-slate-200 placeholder-slate-500 focus:outline-none focus:border-amber-500 w-56"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Sidebar file list */}
        <div className="lg:col-span-4 space-y-4">
          {categories.map((cat) => {
            const items = filteredDocs.filter((d) => d.category === cat);
            if (items.length === 0) return null;
            return (
              <div key={cat} className="bg-[#111827] border border-slate-800 rounded-lg p-3 space-y-2">
                <div className="text-[11px] font-semibold text-amber-400 uppercase tracking-wider px-2">
                  {cat}
                </div>
                <div className="space-y-1">
                  {items.map((doc) => {
                    const active = doc.filename === selectedDoc;
                    return (
                      <button
                        key={doc.filename}
                        type="button"
                        onClick={() => setSelectedDoc(doc.filename)}
                        className={`w-full text-left px-3 py-2 rounded-md transition-colors cursor-pointer flex flex-col gap-0.5 ${
                          active
                            ? 'bg-amber-500/15 border border-amber-500/40 text-slate-50'
                            : 'hover:bg-slate-800/60 border border-transparent text-slate-300'
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-xs font-semibold">{doc.title}</span>
                          <span className="font-mono text-[10px] text-slate-500">{doc.filename}</span>
                        </div>
                        <p className="text-[11px] text-slate-400 line-clamp-1">{doc.description}</p>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>

        {/* Main Document Viewer Pane */}
        <div className="lg:col-span-8 bg-[#111827] border border-slate-800 rounded-lg overflow-hidden flex flex-col min-h-[620px]">
          <div className="px-5 py-3.5 bg-slate-900/90 border-b border-slate-800 flex items-center justify-between gap-4">
            <div className="flex items-center gap-2 font-mono text-xs text-amber-400 font-semibold">
              <span className="w-2 h-2 rounded-full bg-amber-500 animate-pulse" />
              docs/{selectedDoc}
            </div>
            <div className="flex items-center gap-2">
              <div className="bg-slate-800 p-0.5 rounded flex items-center border border-slate-700 text-xs">
                <button
                  type="button"
                  onClick={() => setViewMode('preview')}
                  className={`px-3 py-1 rounded transition-colors cursor-pointer ${
                    viewMode === 'preview' ? 'bg-amber-600 text-slate-950 font-semibold' : 'text-slate-300 hover:text-white'
                  }`}
                >
                  Markdown Preview
                </button>
                <button
                  type="button"
                  onClick={() => setViewMode('raw')}
                  className={`px-3 py-1 rounded transition-colors cursor-pointer ${
                    viewMode === 'raw' ? 'bg-amber-600 text-slate-950 font-semibold' : 'text-slate-300 hover:text-white'
                  }`}
                >
                  Raw Source
                </button>
              </div>
              <button
                type="button"
                onClick={handleCopy}
                className="px-3 py-1 text-[11px] font-semibold bg-slate-800 text-slate-300 border border-slate-700 rounded hover:bg-slate-700 hover:text-slate-50 transition-colors cursor-pointer"
              >
                {copied ? 'Copied!' : 'Copy'}
              </button>
            </div>
          </div>

          <div className="p-6 flex-1 overflow-y-auto max-h-[750px] bg-[#0d1322]">
            {loading ? (
              <div className="flex items-center justify-center h-48 text-xs text-slate-400 font-mono animate-pulse">
                Loading document content...
              </div>
            ) : error ? (
              <div className="p-4 bg-rose-500/10 border border-rose-500/30 rounded text-rose-300 text-xs font-mono">
                Error: {error}
              </div>
            ) : viewMode === 'raw' ? (
              <pre className="text-xs font-mono text-slate-200 whitespace-pre-wrap leading-relaxed bg-slate-950/80 p-5 rounded-lg border border-slate-800 shadow-inner overflow-x-auto">
                {content}
              </pre>
            ) : (
              <div
                className="prose prose-invert max-w-none text-slate-300 text-xs sm:text-sm leading-relaxed space-y-4 [&_h1]:text-xl [&_h1]:font-bold [&_h1]:text-slate-50 [&_h1]:border-b [&_h1]:border-slate-800 [&_h1]:pb-2 [&_h2]:text-lg [&_h2]:font-bold [&_h2]:text-amber-400 [&_h2]:mt-6 [&_h3]:text-base [&_h3]:font-semibold [&_h3]:text-slate-200 [&_h3]:mt-4 [&_code]:font-mono [&_code]:text-cyan-300 [&_code]:bg-slate-900 [&_code]:px-1.5 [&_code]:py-0.5 [&_code]:rounded [&_code]:text-[11px] [&_pre]:bg-slate-950 [&_pre]:p-4 [&_pre]:rounded-lg [&_pre]:border [&_pre]:border-slate-800 [&_pre]:font-mono [&_pre]:text-xs [&_pre]:overflow-x-auto [&_table]:w-full [&_table]:border-collapse [&_table]:my-4 [&_th]:bg-slate-900 [&_th]:border [&_th]:border-slate-700 [&_th]:p-2 [&_th]:text-left [&_th]:text-slate-200 [&_td]:border [&_td]:border-slate-800 [&_td]:p-2 [&_td]:text-slate-300 [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_blockquote]:border-l-4 [&_blockquote]:border-amber-500 [&_blockquote]:pl-4 [&_blockquote]:italic [&_blockquote]:text-slate-400"
                dangerouslySetInnerHTML={{ __html: parsedHtml }}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
