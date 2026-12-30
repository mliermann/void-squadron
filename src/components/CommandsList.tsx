import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { type CommandEntry, verificationCommands } from '../data/projectData';

type CategoryFilter = 'All' | CommandEntry['category'];

const FILTER_OPTIONS: CategoryFilter[] = ['All', 'Run', 'Test & Lint', 'Tools & Build'];

interface CommandsListProps {
  showFilters?: boolean;
}

export function CommandsList({ showFilters = false }: CommandsListProps) {
  const [filter, setFilter] = useState<CategoryFilter>('All');
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  const handleCopy = (cmd: string) => {
    void navigator.clipboard?.writeText(cmd);
    setCopiedCmd(cmd);
    window.setTimeout(() => setCopiedCmd(null), 1600);
  };

  const visible =
    filter === 'All'
      ? verificationCommands
      : verificationCommands.filter((item) => item.category === filter);

  return (
    <div className="space-y-4">
      {showFilters && (
        <div className="flex flex-wrap items-center gap-1 p-1 bg-[#111827] border border-slate-800 rounded-md w-fit">
          {FILTER_OPTIONS.map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => setFilter(option)}
              className={`px-3 py-1.5 text-xs font-semibold rounded transition-colors cursor-pointer whitespace-nowrap shrink-0 ${
                filter === option
                  ? 'bg-slate-800 text-slate-50'
                  : 'text-slate-400 hover:text-slate-100'
              }`}
            >
              {option}
            </button>
          ))}
        </div>
      )}

      <div className="bg-[#111827] border border-slate-800 rounded-lg divide-y divide-slate-800">
        {visible.map((item) => (
          <div
            key={item.cmd}
            className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-5 py-3.5"
          >
            <div className="min-w-0 space-y-0.5">
              <div className="text-xs text-slate-400">
                <span>{item.label}</span>
                <span className="mx-1.5 text-slate-600" aria-hidden="true">·</span>
                <span>{item.category}</span>
              </div>
              <code className="block text-xs sm:text-sm font-mono text-slate-100 break-all">
                {item.cmd}
              </code>
              {item.note && (
                <p className="text-xs text-slate-500 leading-relaxed">{item.note}</p>
              )}
            </div>
            <button
              type="button"
              onClick={() => handleCopy(item.cmd)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-200 bg-slate-800 hover:bg-slate-700 rounded transition-colors cursor-pointer whitespace-nowrap shrink-0 self-start sm:self-center"
            >
              {copiedCmd === item.cmd ? (
                <>
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                  Copied
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5" />
                  Copy
                </>
              )}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
