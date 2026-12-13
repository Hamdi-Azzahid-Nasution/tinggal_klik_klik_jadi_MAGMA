import { Link, useNavigate } from 'react-router-dom';
import { useState } from 'react';
import { Card, DemoTag, PageTitle } from '../components/ui';
import { useApp } from '../context/AppContext';
import { fmtDateWIB, fmtWIB } from '../lib/format';

export default function Volcanoes() {
  const a = useApp();
  const nav = useNavigate();
  const [sel, setSel] = useState(a.selectedId);
  const v = a.volcanoes.find((x) => x.id === sel) ?? a.volcanoes[0];
  if (!v) return <PageTitle title="Volcano Monitoring" sub="Loading…" />;
  return (
    <>
      <PageTitle title="Volcano Monitoring" sub="Eruption reports and VONA information (source: MAGMA Indonesia; demonstration data for now)." />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {a.volcanoes.map((x) => (
          <button key={x.id} onClick={() => setSel(x.id)} className={`rounded-xl border bg-white p-4 text-left shadow-sm transition ${x.id === v.id ? 'border-sky-500 ring-2 ring-sky-200' : 'border-slate-200 hover:border-slate-300'}`}>
            <div className="flex items-center justify-between"><b>{x.name}</b>{x.report ? <span className="rounded bg-orange-100 px-1.5 py-0.5 text-[10px] font-bold text-orange-700">{x.report.vona ?? '—'}</span> : <span className="text-xs text-slate-400">No report</span>}</div>
            <div className="mt-1 text-xs text-slate-500">{x.region}</div>
            <div className="mt-2 text-xs tabular-nums text-slate-600">{x.report ? `${x.report.columnKm} km · ${fmtWIB(x.report.time)}` : '— · —'}</div>
          </button>
        ))}
      </div>

      <Card className="mt-4" title={<>{v.name} {v.report && <DemoTag mode="demo" />}</>}>
        <dl className="grid gap-3 text-sm sm:grid-cols-4">
          <div><dt className="text-xs text-slate-500">Location</dt><dd className="tabular-nums">{v.lat.toFixed(3)}, {v.lng.toFixed(3)}</dd></div>
          <div><dt className="text-xs text-slate-500">Latest report</dt><dd>{fmtWIB(v.report?.time)}</dd></div>
          <div><dt className="text-xs text-slate-500">Ash column</dt><dd>{v.report ? `${v.report.columnKm} km` : '—'}</dd></div>
          <div><dt className="text-xs text-slate-500">VONA</dt><dd>{v.report?.vona ?? '—'}</dd></div>
        </dl>
        <div className="mt-4 flex flex-wrap gap-2">
          {v.report
            ? <button className="rounded-lg bg-[#0B1220] px-4 py-2 text-sm font-medium text-white" onClick={() => { a.selectVolcano(v.id); nav('/map'); }}>Analyze Ash Dispersion</button>
            : <><span className="self-center text-sm text-slate-500">No eruption report to analyze.</span><Link to="/simulation" className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium">Open Simulation Center</Link></>}
        </div>
        <h3 className="mb-1 mt-5 text-sm font-semibold">Eruption history</h3>
        {v.history.length ? (
          <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-xs text-slate-500"><tr><th className="py-1">Date</th><th>Time</th><th>Ash column</th><th>VONA</th></tr></thead>
            <tbody>{v.history.map((h, i) => <tr key={i} className="border-t border-slate-100"><td className="py-1.5">{fmtDateWIB(h.time)}</td><td>{fmtWIB(h.time)}</td><td>{h.columnKm} km</td><td>{h.vona ?? '—'}</td></tr>)}</tbody></table></div>
        ) : <p className="text-sm text-slate-500">No eruption history available.</p>}
        <p className="mt-3 text-xs text-slate-400">VONA is shown as a reference only. This system does not issue VONA and is not an official source.</p>
      </Card>
    </>
  );
}
