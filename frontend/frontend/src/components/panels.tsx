import { Link } from 'react-router-dom';
import { Compass, LevelBadge, NoAnalysis } from './ui';
import { compassLabel, MITIGATION } from '../lib/rules';
import { fmtEta, fmtKm, fmtUg } from '../lib/format';
import type { Analysis, AreaImpact, Horizon, Scenario } from '../types';

export function LiveImpactPanel({ analysis, scenario, horizon }: { analysis: Analysis | null; scenario: Scenario | null; horizon: Horizon }) {
  if (!scenario) return <NoAnalysis reason="loading" />;
  if (!analysis) return <NoAnalysis reason={scenario.status === 'no-wind' ? 'no-wind' : 'no-report'} />;
  const w = scenario.wind!;
  const hits = analysis.areas.filter((a) => a.firstHorizon && a.firstHorizon <= horizon);
  const apt = analysis.airports[horizon].filter((a) => a.intersects);
  return (
    <div className="space-y-3 text-sm">
      <div>
        <div className="text-base font-semibold">{scenario.volcano.name}</div>
        <div className="text-slate-600 tabular-nums">Ash column {scenario.columnKm} km · {analysis.pressureHpa} hPa</div>
        <div className="text-slate-600 tabular-nums">Wind from {Math.round(w.fromDeg)}° ({compassLabel(w.fromDeg)}) at {w.speedKmh} km/h</div>
        <div className="font-medium text-slate-800 tabular-nums">Ash moves toward {compassLabel(analysis.moveToDeg)} ({Math.round(analysis.moveToDeg)}°)</div>
      </div>
      <Compass toDeg={analysis.moveToDeg} />
      <div className="rounded-lg bg-slate-50 p-3">
        <div><b className="tabular-nums">{hits.length}</b> potentially affected area(s) within +{horizon} h</div>
        <div><b className="tabular-nums">{apt.length}</b> airport(s) overlapping the estimate{apt.length ? `: ${apt.map((a) => a.airport.iata_code ?? a.airport.ident).join(', ')}` : ''}</div>
        {!hits.length && <p className="mt-1 text-xs text-slate-500">No overlap found in the model at this horizon. This does not mean any area is certainly safe.</p>}
      </div>
    </div>
  );
}

export function AreaDetail({ area, mapLink = true }: { area: AreaImpact; mapLink?: boolean }) {
  return (
    <div className="space-y-3 text-sm">
      <div className="flex items-start justify-between gap-2">
        <div><div className="text-base font-semibold">{area.name}</div><div className="text-slate-500">{area.kabupaten}</div></div>
        <LevelBadge level={area.level} />
      </div>
      <dl className="grid grid-cols-2 gap-2 tabular-nums">
        <div><dt className="text-xs text-slate-500">ETA</dt><dd className="font-medium">{fmtEta(area.etaMin)}</dd></div>
        <div><dt className="text-xs text-slate-500">Distance from source</dt><dd className="font-medium">{fmtKm(area.distKm)}</dd></div>
        <div><dt className="text-xs text-slate-500">PM10</dt><dd className="font-medium">{fmtUg(area.pm10)}</dd></div>
        <div><dt className="text-xs text-slate-500">PM2.5</dt><dd className="font-medium">{fmtUg(area.pm25)}</dd></div>
        <div><dt className="text-xs text-slate-500">First inside estimate</dt><dd className="font-medium">{area.firstHorizon ? `+${area.firstHorizon} h` : '—'}</dd></div>
      </dl>
      {area.triggers.length > 0 && <p className="text-xs text-slate-500">Triggered by: {area.triggers.join('; ')}.</p>}
      {area.incomplete && <p className="rounded bg-amber-50 p-2 text-xs text-amber-800">Air-quality data is incomplete; classification uses the dispersion polygon only.</p>}
      <div>
        <h3 className="mb-1 font-semibold">Mitigasi kesehatan</h3>
        <ul className="list-disc space-y-1 pl-5 text-slate-700">{MITIGATION[area.level].map((m) => <li key={m}>{m}</li>)}</ul>
      </div>
      {mapLink && <Link className="inline-block rounded-lg bg-[#0B1220] px-3 py-2 text-xs font-medium text-white" to={`/map?lat=${area.lat}&lng=${area.lng}&label=${encodeURIComponent(area.name)}`}>View on Map</Link>}
      <p className="text-[11px] text-slate-400">Area point is approximate (not an administrative boundary). General guidance only; official instructions take priority.</p>
    </div>
  );
}
