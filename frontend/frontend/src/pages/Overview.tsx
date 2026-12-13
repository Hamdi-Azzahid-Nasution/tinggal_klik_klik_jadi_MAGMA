import { Link } from 'react-router-dom';
import { Card, DemoTag, HorizonToggle, LevelBadge, PageTitle, Skeleton } from '../components/ui';
import { LiveImpactPanel } from '../components/panels';
import AshMap from '../components/AshMap';
import { useApp } from '../context/AppContext';
import { fmtWIB } from '../lib/format';
import { levelRank } from '../lib/rules';
import type { Level } from '../types';

export default function Overview() {
  const a = useApp();
  if (a.status === 'loading') return <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-24" />)}<Skeleton className="h-96 sm:col-span-2 xl:col-span-4" /></div>;
  const { analysis, scenario, horizon } = a;
  const withReport = a.volcanoes.filter((v) => v.report);
  const latest = [...withReport].sort((x, y) => +new Date(y.report!.time) - +new Date(x.report!.time))[0];
  const affected = analysis?.areas.filter((x) => x.firstHorizon) ?? [];
  const top = affected.reduce<Level>((m, x) => (levelRank(x.level) > levelRank(m) ? x.level : m), 'NONE');
  const airHits = analysis?.airports[horizon].filter((x) => x.intersects).length ?? 0;
  const counts = (['HIGH', 'MEDIUM', 'LOW'] as const).map((l) => [l, affected.filter((x) => x.level === l).length] as const);

  const cards = [
    { t: 'Monitored Volcanoes', v: `${a.volcanoes.length} / ${withReport.length}`, s: 'monitored / with eruption report' },
    { t: 'Latest VONA Alert Level', v: latest?.report?.vona ?? '—', s: latest ? `${latest.name} · ${fmtWIB(latest.report!.time)}` : 'No report', demo: true },
    { t: 'Potentially Affected Areas', v: String(affected.length), s: analysis ? `up to +3 h · highest ${top === 'NONE' ? '—' : top}` : 'no estimate available' },
    { t: 'Airports within Estimated Dispersion', v: String(airHits), s: `at +${horizon} hour${horizon > 1 ? 's' : ''}` },
  ];
  return (
    <>
      <PageTitle title="Overview Dashboard" sub="Estimated volcanic ash dispersion for East Java: +1, +2 and +3 hours after eruption." />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((c) => (
          <Card key={c.t}><div className="flex items-center justify-between text-xs text-slate-500">{c.t}{(c.demo || scenario?.mode === 'simulation') && <DemoTag mode={scenario?.mode ?? 'demo'} />}</div>
            <div className="mt-1 text-2xl font-bold tabular-nums">{c.v}</div><div className="text-xs text-slate-500">{c.s}</div></Card>
        ))}
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_340px]">
        <Card title="Ash Dispersion Map" action={<HorizonToggle value={horizon} onChange={a.setHorizon} />}>
          <div className="h-[420px]"><AshMap analysis={analysis} volcano={scenario?.volcano} volcanoes={a.volcanoes} airports={a.airports} boundaries={a.boundaries} horizon={horizon} onSelectVolcano={a.selectVolcano} /></div>
          <div className="mt-3 flex flex-wrap gap-2">
            <Link to="/map" className="rounded-lg bg-[#0B1220] px-3 py-2 text-sm font-medium text-white">View Full Map</Link>
            <Link to="/impact" className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium">View Detailed Impact Report</Link>
          </div>
        </Card>
        <div className="space-y-4">
          <Card title="Live Impact Panel" action={scenario && <DemoTag mode={scenario.mode} />}><LiveImpactPanel analysis={analysis} scenario={scenario} horizon={horizon} /></Card>
          <Card title="Exposure Summary (up to +3 h)">
            <div className="flex flex-wrap gap-2">{counts.map(([l, n]) => <div key={l} className="flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2"><LevelBadge level={l} /><b className="tabular-nums">{n}</b></div>)}</div>
          </Card>
        </div>
      </div>

      <Card title="Recent Eruption Reports" className="mt-4">
        <div className="overflow-x-auto"><table className="w-full text-left text-sm">
          <thead className="text-xs text-slate-500"><tr><th className="py-1 pr-3">Volcano</th><th className="pr-3">Time</th><th className="pr-3">Ash column</th><th>VONA</th></tr></thead>
          <tbody>{a.volcanoes.map((v) => (
            <tr key={v.id} className="border-t border-slate-100"><td className="py-2 pr-3 font-medium">{v.name}</td>
              <td className="pr-3 tabular-nums">{fmtWIB(v.report?.time)}</td><td className="pr-3 tabular-nums">{v.report ? `${v.report.columnKm} km` : '—'}</td>
              <td>{v.report?.vona ?? '—'} {v.report && <DemoTag mode="demo" />}</td></tr>))}</tbody>
        </table></div>
      </Card>
    </>
  );
}
