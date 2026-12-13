import { useState } from 'react';
import { Link } from 'react-router-dom';
import { LocateFixed, Search } from 'lucide-react';
import { Card, DataSourceBadge, PageTitle } from '../components/ui';
import { AreaDetail } from '../components/panels';
import { useApp } from '../context/AppContext';
import { useScenario } from '../context/ScenarioContext';
import { assessPlace } from '../lib/analysis';
import { findRegion } from '../lib/geo';
import { airQualityService } from '../services';
import type { AreaImpact, Place } from '../types';

export default function Location() {
  const a = useApp();
  const { activeVolcano, matchingSimulationResult } = useScenario();
  const [q, setQ] = useState('');
  const [result, setResult] = useState<AreaImpact | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const matches = q.trim().length >= 2 ? a.places.filter((p) => `${p.name} ${p.kabupaten}`.toLowerCase().includes(q.toLowerCase())).slice(0, 8) : [];
  const ready = a.analysis !== null;

  const check = (p: Place) => {
    if (!a.analysis) { setResult(null); setNote('No dispersion estimate is available for the selected volcano, so the status is unknown. Please follow official PVMBG/BPBD information.'); return; }
    setNote(null);
    setResult(assessPlace(p, a.analysis.scenario, a.analysis.polygons, airQualityService.get));
  };
  const gps = () => {
    if (!navigator.geolocation) { setNote('Geolocation is not supported. Use manual search below; status is unknown for now.'); return; }
    setBusy(true); setResult(null); setNote(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setBusy(false);
        const { latitude: lat, longitude: lng } = pos.coords;
        check({ id: 'gps', name: 'Your location', kabupaten: findRegion(lat, lng, a.boundaries) ?? 'Outside East Java boundaries', lat, lng });
      },
      () => { setBusy(false); setNote('Location permission was denied or unavailable. Status is unknown. Please search for a sub-district manually.'); },
      { timeout: 10000 },
    );
  };

  return (
    <>
      <PageTitle title="Location Checker" sub="Check whether a location falls inside the estimated ash area." />
      {activeVolcano && (
        <Card className="mb-4" title="Gunung Aktif pada Skenario">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-700">
            <span>
              <b>{activeVolcano.name} ({activeVolcano.code})</b>
              {activeVolcano.latitude != null && activeVolcano.longitude != null
                ? ` · ${activeVolcano.latitude.toFixed(3)}, ${activeVolcano.longitude.toFixed(3)}`
                : ''}
              {matchingSimulationResult ? ' · Simulasi backend tersedia' : ' · Simulasi backend belum dijalankan'}
            </span>
            <Link to="/simulation" className="font-medium underline">Buka Simulation Center</Link>
          </div>
        </Card>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Choose a location" action={<DataSourceBadge status="frontend_demo" />}>
          <button onClick={gps} disabled={busy} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-[#0B1220] px-4 text-sm font-medium text-white disabled:opacity-60">
            <LocateFixed size={16} />{busy ? 'Getting location…' : 'Use My Current Location'}
          </button>
          <p className="mt-1 text-xs text-slate-500">GPS is used only after you grant permission. Your location is not stored.</p>
          <div className="relative mt-4">
            <Search size={16} className="absolute left-3 top-2.5 text-slate-400" />
            <input value={q} onChange={(e) => { setQ(e.target.value); setResult(null); setNote(null); }} placeholder="Search sub-district, e.g. Candipuro" aria-label="Search area" className="min-h-10 w-full rounded-lg border border-slate-300 pl-9 pr-3 text-sm" />
          </div>
          {q.trim().length >= 2 && !matches.length && <p className="mt-2 text-sm text-slate-500">No area found. Try another spelling.</p>}
          <ul className="mt-2 divide-y divide-slate-100">{matches.map((p) => (
            <li key={p.id}><button onClick={() => check(p)} className="w-full px-1 py-2 text-left text-sm hover:bg-slate-50"><b>{p.name}</b> <span className="text-slate-500">· {p.kabupaten}</span></button></li>))}</ul>
          {!ready && a.scenario && <p className="mt-3 rounded bg-amber-50 p-2 text-xs text-amber-800">The selected volcano has no active estimate. Choose a volcano with a report (e.g. Semeru) or run a simulation.</p>}
        </Card>

        <Card title="Result">
          {note && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{note}</p>}
          {result ? (
            <div className="space-y-3">
              {result.firstHorizon
                ? <p className="text-sm">This location is inside the estimated ash area from <b>+{result.firstHorizon} hour{result.firstHorizon > 1 ? 's' : ''}</b>.</p>
                : <p className="text-sm">Outside the estimated area of the model. <b>This is not a guarantee of safety.</b></p>}
              <AreaDetail area={result} mapLink={false} />
              <Link to={`/map?lat=${result.lat}&lng=${result.lng}&label=${encodeURIComponent(result.name)}`} className="inline-block rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium">View on Map</Link>
              <p className="text-[11px] text-slate-400">{a.analysis?.scenario.mode === 'simulation' ? 'SIMULATION result.' : 'DEMO data.'}</p>
            </div>
          ) : !note && <p className="text-sm text-slate-500">Results will appear here.</p>}
        </Card>
      </div>
    </>
  );
}
