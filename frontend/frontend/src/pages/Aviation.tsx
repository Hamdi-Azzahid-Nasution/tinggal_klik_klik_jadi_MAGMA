import { useState } from 'react';
import AshMap from '../components/AshMap';
import { Card, HorizonToggle, NoAnalysis, PageTitle } from '../components/ui';
import { useApp } from '../context/AppContext';
import { fmtKm } from '../lib/format';
import { airportService } from '../services';

export default function Aviation() {
  const a = useApp();
  const [sel, setSel] = useState<string | null>(null);
  const impacts = a.analysis?.airports[a.horizon] ?? null;
  const cur = impacts?.find((x) => x.airport.ident === sel) ?? null;
  const status = (v: boolean | null) => (v === null ? 'Unknown' : v ? 'Overlaps estimate' : 'No overlap in model');

  return (
    <>
      <PageTitle title="Aviation Risk Monitoring" sub="Checks whether airport points fall inside the estimated ash polygon." />
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="text-sm text-slate-600">
          <b className="tabular-nums">{a.airports.length}</b> airports monitored · <b className="tabular-nums">{impacts?.filter((x) => x.intersects).length ?? 0}</b> overlapping
        </div>
        <HorizonToggle value={a.horizon} onChange={a.setHorizon} />
      </div>
      {!a.analysis && <div className="mb-3"><NoAnalysis reason={!a.scenario ? 'loading' : a.scenario.status === 'no-wind' ? 'no-wind' : 'no-report'} /></div>}
      <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
        <div className="space-y-4">
          <div className="h-80 overflow-hidden rounded-xl border border-slate-200">
            <AshMap analysis={a.analysis} volcano={a.scenario?.volcano} volcanoes={a.volcanoes} airports={a.airports} boundaries={a.boundaries} horizon={a.horizon}
              layers={{ plume: true, volcanoes: true, airports: true, boundaries: false, wind: false, areas: false }} onSelectAirport={setSel} selectedAirport={sel ?? undefined} />
          </div>
          <Card>
            <div className="overflow-x-auto"><table className="w-full text-left text-sm">
              <thead className="text-xs text-slate-500"><tr><th className="py-1 pr-3">Airport</th><th className="pr-3">Code</th><th className="pr-3">Distance from source</th><th>Status</th></tr></thead>
              <tbody>{a.airports.map((ap) => {
                const im = impacts?.find((x) => x.airport.ident === ap.ident);
                return (
                  <tr key={ap.ident} onClick={() => setSel(ap.ident)} className={`cursor-pointer border-t border-slate-100 hover:bg-slate-50 ${sel === ap.ident ? 'bg-sky-50' : ''}`}>
                    <td className="py-2 pr-3 font-medium">{ap.name}</td><td className="pr-3">{ap.iata_code ?? ap.ident}</td>
                    <td className="pr-3 tabular-nums">{fmtKm(im?.distSourceKm)}</td>
                    <td><span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${im?.intersects ? 'bg-red-50 text-red-700' : im?.intersects === false ? 'bg-slate-100 text-slate-600' : 'bg-slate-100 text-slate-500'}`}>{im ? status(im.intersects) : 'Unknown'}</span></td>
                  </tr>);
              })}</tbody>
            </table></div>
          </Card>
        </div>
        <Card title="Airport detail">
          {cur ? (
            <div className="space-y-2 text-sm">
              <div className="text-base font-semibold">{cur.airport.name} ({cur.airport.iata_code ?? cur.airport.ident})</div>
              <div className="text-slate-500">{cur.airport.municipality}</div>
              <p className="font-medium">{cur.intersects === null ? 'Unknown: not enough data.' : cur.intersects ? 'Overlaps the estimated ash area.' : 'No geographic overlap found in the model with the estimated ash.'}</p>
              <dl className="grid grid-cols-2 gap-2 tabular-nums">
                <div><dt className="text-xs text-slate-500">Distance from source</dt><dd>{fmtKm(cur.distSourceKm)}</dd></div>
                <div><dt className="text-xs text-slate-500">Distance to polygon</dt><dd>{fmtKm(cur.distPlumeKm)}</dd></div>
                <div className="col-span-2"><dt className="text-xs text-slate-500">VONA reference</dt><dd>{airportService.vonaRef(cur.airport.iata_code) ?? '—'}</dd></div>
              </dl>
            </div>
          ) : <p className="text-sm text-slate-500">Select an airport on the map or in the table.</p>}
          <p className="mt-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-900">This is geographic overlap only. It is not an operational status. Check official aviation sources.</p>
        </Card>
      </div>
    </>
  );
}
