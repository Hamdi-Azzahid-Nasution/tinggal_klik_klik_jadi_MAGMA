import type { ReactNode } from 'react';
import { compassLabel, LEVEL_META } from '../lib/rules';
import { getDataSourceMeta, type DataSourceMeta, type DataSourceStatusKey } from '../lib/dataSource';
import type { Horizon, Level } from '../types';
import { useApp } from '../context/AppContext';

export function LevelBadge({ level }: { level: Level }) {
  const m = LEVEL_META[level];
  return <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ${m.cls}`}><span aria-hidden>{m.symbol}</span>{m.label}</span>;
}

export function Card({ title, children, className = '', action }: { title?: ReactNode; children: ReactNode; className?: string; action?: ReactNode }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white p-4 shadow-sm ${className}`}>
      {(title || action) && <div className="mb-3 flex items-center justify-between gap-2"><h2 className="text-sm font-semibold text-slate-800">{title}</h2>{action}</div>}
      {children}
    </section>
  );
}

export function PageTitle({ title, sub }: { title: string; sub?: string }) {
  return <div className="mb-4"><h1 className="text-xl font-bold text-slate-900">{title}</h1>{sub && <p className="text-sm text-slate-500">{sub}</p>}</div>;
}

export function HorizonToggle({ value, onChange }: { value: Horizon; onChange: (h: Horizon) => void }) {
  return (
    <div role="group" aria-label="Forecast horizon" className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
      {([1, 2, 3] as Horizon[]).map((h) => (
        <button key={h} onClick={() => onChange(h)} aria-pressed={value === h}
          className={`min-h-9 min-w-16 rounded-md px-3 text-sm font-medium transition ${value === h ? 'bg-[#0B1220] text-white' : 'text-slate-600 hover:bg-slate-100'}`}>
          +{h} {h === 1 ? 'Hour' : 'Hours'}
        </button>
      ))}
    </div>
  );
}

export function Compass({ toDeg }: { toDeg: number }) {
  return (
    <figure className="flex items-center gap-3">
      <svg viewBox="0 0 80 80" className="h-20 w-20 shrink-0" role="img" aria-label={`Ash moves toward ${compassLabel(toDeg)}`}>
        <circle cx="40" cy="40" r="36" fill="#fff" stroke="#E2E8F0" strokeWidth="2" />
        {['N', 'E', 'S', 'W'].map((l, i) => (
          <text key={l} x={40 + 30 * Math.sin((i * Math.PI) / 2)} y={43 - 30 * Math.cos((i * Math.PI) / 2)} fontSize="8" textAnchor="middle" fill="#64748B">{l}</text>
        ))}
        <g transform={`rotate(${toDeg} 40 40)`}>
          <path d="M40 12 L47 40 L40 35 L33 40 Z" fill="#2563EB" />
          <line x1="40" y1="35" x2="40" y2="62" stroke="#2563EB" strokeWidth="3" strokeLinecap="round" />
        </g>
      </svg>
      <figcaption className="text-xs text-slate-500"><b className="block text-sm text-slate-800">Toward {compassLabel(toDeg)} ({Math.round(toDeg)}°)</b>Arrow = direction ash moves</figcaption>
    </figure>
  );
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-slate-200 ${className}`} />;
}

/** Penjelasan ketika tidak ada poligon (tanpa menyatakan wilayah pasti aman). */
export function NoAnalysis({ reason }: { reason: 'no-report' | 'no-wind' | 'loading' }) {
  const { scenario } = useApp();
  const msg = {
    loading: 'Loading data…',
    'no-report': `No eruption report for ${scenario?.volcano.name ?? 'this volcano'}, so no dispersion estimate is drawn. You can run a scenario in the Simulation Center.`,
    'no-wind': 'Wind data is unavailable, so the dispersion polygon is not drawn. No substitute values are used.',
  }[reason];
  return <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-600">{msg}</div>;
}

export function DemoTag({ mode }: { mode: 'demo' | 'simulation' }) {
  return mode === 'simulation'
    ? <span className="rounded bg-purple-100 px-1.5 py-0.5 text-[10px] font-bold text-purple-700">SIMULATION</span>
    : <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-700">DEMO</span>;
}

export function DataSourceBadge({
  status,
  meta,
}: {
  status?: DataSourceStatusKey;
  meta?: DataSourceMeta;
}) {
  const resolved = meta ?? getDataSourceMeta(status ?? 'frontend_demo');
  return (
    <span
      data-testid="data-source-badge"
      className={`inline-flex items-center rounded px-2 py-0.5 text-[10px] font-bold tracking-wide ${resolved.badgeClass}`}
    >
      {resolved.label}
    </span>
  );
}
