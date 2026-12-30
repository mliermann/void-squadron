import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { roadmapPhases, verificationCommands } from '../data/projectData';

export function RoadmapSection() {
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  const handleCopy = (cmd: string) => {
    void navigator.clipboard?.writeText(cmd);
    setCopiedCmd(cmd);
    window.setTimeout(() => setCopiedCmd(null), 1600);
  };

  return (
    <div className="space-y-12 pt-4">
      <div className="space-y-2 border-b border-slate-800 pb-6">
        <h2 className="text-3xl font-bold text-slate-50">Roadmap &amp; Local Verification</h2>
        <p className="text-sm text-slate-400 max-w-2xl">
          Every phase from 0 to 5 is authored in Python and documented. Unexecuted desktop runtime
          checks are marked explicitly below rather than reported as passing.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {roadmapPhases.map((p) => (
          <div key={p.id} className="bg-[#111827] border border-slate-800 rounded-lg p-5 space-y-4">
            <div className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-mono text-amber-400 font-semibold">{p.phase}</span>
                <span className="text-slate-400">{p.codeStatus}</span>
              </div>
              <h3 className="text-lg font-bold text-slate-50">{p.title}</h3>
            </div>
            <p className="text-sm text-slate-400 leading-relaxed">{p.summary}</p>
            <ul className="space-y-1.5 text-xs text-slate-300 border-t border-slate-800 pt-3">
              {p.deliverables.map((d) => (
                <li key={d}>· {d}</li>
              ))}
            </ul>
            <div className="text-xs font-medium text-cyan-400 pt-1">
              Status: {p.verificationStatus}
            </div>
          </div>
        ))}
      </div>

      <section className="space-y-4">
        <h3 className="text-xl font-bold text-slate-50">Local Desktop Verification Commands</h3>
        <p className="text-sm text-slate-400">
          Run these on a Python 3.12+ workstation with <span className="font-mono text-slate-200">uv</span> installed.
        </p>

        <div className="bg-[#111827] border border-slate-800 rounded-lg divide-y divide-slate-800">
          {verificationCommands.map((item) => (
            <div
              key={item.cmd}
              className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-5 py-3.5"
            >
              <div className="min-w-0">
                <div className="text-xs text-slate-400">{item.label}</div>
                <code className="text-xs sm:text-sm font-mono text-slate-100 break-all">
                  {item.cmd}
                </code>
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
      </section>
    </div>
  );
}
