import { roadmapPhases } from '../data/projectData';
import { CommandsList } from './CommandsList';

export function RoadmapSection() {
  return (
    <div className="space-y-12 pt-4">
      <div className="space-y-2 border-b border-slate-800 pb-6">
        <h2 className="text-3xl font-bold text-slate-50">Roadmap &amp; Local Verification</h2>
        <p className="text-sm text-slate-400 max-w-2xl">
          Phases 0–6 are implemented and verified headless (41 automated tests + 120-run telemetry
          balance sweeps). Desktop OpenGL launch and live human playtest commands remain documented
          below.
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

        <CommandsList />
      </section>
    </div>
  );
}
