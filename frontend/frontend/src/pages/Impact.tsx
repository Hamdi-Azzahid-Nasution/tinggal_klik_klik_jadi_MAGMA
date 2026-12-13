import { useMemo, useState } from 'react';
import { Card, LevelBadge, NoAnalysis, PageTitle } from '../components/ui';
import { AreaDetail } from '../components/panels';
import { useApp } from '../context/AppContext';
import { fmtEta, fmtKm, fmtUg } from '../lib/format';
import { levelRank } from '../lib/rules';
import type { Level } from '../types';

type SortKey = 'eta' | 'name' | 'dist' | 'pm10' | 'level';

export default function Impact() {
  const a = useApp();
  const [q, setQ] = useState('');
  const [lvl, setLvl] = useState<'ALL' | Level>('ALL');
  const [sort, setSort] = useState<SortKey>('eta');
  const [sel, setSel] = useState<string | null>(null);

  const rows = useMemo(() => {
    const base = (a.analysis?.areas ?? []).filter((x) => x.level !== 'NONE');
    const f = base.filter((x) => (lvl === 'ALL' || x.level === lvl) && `${x.name} ${x.kabupaten}`.toLowerCase().includes(q.toLowerCase()));
    const n = (v: number | null, d = Infinity) => v ?? d;
    return f.sort((x, y) => ({
      eta: n(x.etaMin) - n(y.etaMin), name: x.name.localeCompare(y.name), dist: x.distKm - y.distKm,
      pm10: n(y.pm10, -1) - n(x.pm10, -1), level: levelRank(y.level) - levelRank(x.level),
    }[sort]));
  }, [a.analysis, q, lvl, sort]);
  const selected = rows.find((r) => r.id === sel) ?? null;

  return (
    <>
      <PageTitle title="Impact & Air Quality" sub="Potentially affected areas, estimated arrival time (ETA), PM10/PM2.5 and health guidance." />
      {!a.analysis ? <NoAnalysis reason={!a.scenario ? 'loading' : a.scenario.status === 'no-wind' ? 'no-wind' : 'no-report'} /> : (
        <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
          <Card>
            <div className="mb-3 flex flex-wrap gap-2">
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search area or regency…" aria-label="Search" className="min-h-9 flex-1 rounded-lg border border-slate-300 px-3 text-sm" />
              <select value={lvl} onChange={(e) => setLvl(e.target.value as any)} aria-label="Filter level" className="min-h-9 rounded-lg border border-slate-300 px-2 text-sm">
                <option value="ALL">All levels</option>{(['HIGH', 'MEDIUM', 'LOW', 'UNKNOWN'] as const).map((l) => <option key={l}>{l}</option>)}
              </select>
              <select value={sort} onChange={(e) => setSort(e.target.value as SortKey)} aria-label="Sort by" className="min-h-9 rounded-lg border border-slate-300 px-2 text-sm">
                <option value="eta">Sort: ETA</option><option value="level">Sort: Exposure</option><option value="dist">Sort: Distance</option><option value="pm10">Sort: PM10</option><option value="name">Sort: Name</option>
              </select>
            </div>
            {rows.length === 0 ? <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-600">No overlap was found in the model for these filters. This does not mean any area is certainly safe.</p> : (
              <div className="overflow-x-auto"><table className="w-full text-left text-sm">
                <thead className="text-xs text-slate-500"><tr><th className="py-1 pr-3">Area</th><th className="pr-3">Exposure</th><th className="pr-3">ETA</th><th className="pr-3">PM10</th><th className="pr-3">PM2.5</th><th>Distance</th></tr></thead>
                <tbody>{rows.map((r) => (
                  <tr key={r.id} onClick={() => setSel(r.id)} className={`cursor-pointer border-t border-slate-100 tabular-nums hover:bg-slate-50 ${sel === r.id ? 'bg-sky-50' : ''}`}>
                    <td className="py-2 pr-3"><div className="font-medium">{r.name}</div><div className="text-xs text-slate-500">{r.kabupaten}</div></td>
                    <td className="pr-3"><LevelBadge level={r.level} /></td><td className="pr-3">{fmtEta(r.etaMin)}</td>
                    <td className="pr-3">{fmtUg(r.pm10)}</td><td className="pr-3">{fmtUg(r.pm25)}</td><td>{fmtKm(r.distKm)}</td></tr>))}</tbody>
              </table></div>
            )}
            <p className="mt-3 text-xs text-slate-400">{a.scenario?.mode === 'simulation' ? 'SIMULATION results. ' : 'DEMO data. '}Areas are approximate points; PM values are model/demo estimates, not station measurements.</p>
          </Card>
          <Card title="Area detail">{selected ? <AreaDetail area={selected} /> : <p className="text-sm text-slate-500">Select a row to see details and recommendations.</p>}</Card>
        </div>
      )}
    </>
  );
}
