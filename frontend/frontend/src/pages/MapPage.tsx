import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import AshMap, { DEFAULT_LAYERS, type Layers } from '../components/AshMap';
import PlumeImpactMap, { type PlumeMapLayers } from '../components/PlumeImpactMap';
import { Card, DataSourceBadge, HorizonToggle, NoAnalysis } from '../components/ui';
import { LiveImpactPanel } from '../components/panels';
import { useApp } from '../context/AppContext';
import { useScenario } from '../context/ScenarioContext';
import { resolveSimulationDataSourceStatus } from '../lib/dataSource';

const LAYER_LABEL: Record<keyof Layers, string> = { plume: 'Dispersion polygon', volcanoes: 'Volcanoes', airports: 'Airports', boundaries: 'Administrative boundaries (regency/city)', wind: 'Wind arrows', areas: 'Affected areas' };

export default function MapPage() {
  const a = useApp();
  const { activeVolcano, matchingSimulationResult, dataMode } = useScenario();
  const sourceMeta = resolveSimulationDataSourceStatus({ result: matchingSimulationResult, dataMode });
  const [layers, setLayers] = useState<Layers>(DEFAULT_LAYERS);
  const [simHorizon, setSimHorizon] = useState<'all' | 1 | 2 | 3>('all');
  const [simLayers, setSimLayers] = useState<PlumeMapLayers>({
    positions: true,
    trajectory: true,
    corridor: true,
    airports: true,
  });
  const [q] = useSearchParams();
  const lat = parseFloat(q.get('lat') ?? ''), lng = parseFloat(q.get('lng') ?? '');
  const pin = isFinite(lat) && isFinite(lng) ? { pos: [lat, lng] as [number, number], label: q.get('label') ?? 'Selected location' } : null;

  if (matchingSimulationResult) {
    return (
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="inline-flex items-center gap-2 text-xl font-bold">
            Ash Dispersion Map: {matchingSimulationResult.plume.volcano.name} ({matchingSimulationResult.plume.volcano.code})
            <DataSourceBadge meta={sourceMeta} />
          </h1>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            {(['all', 1, 2, 3] as const).map((h) => (
              <button
                key={String(h)}
                type="button"
                onClick={() => setSimHorizon(h)}
                className={`rounded-md border px-2.5 py-1 font-medium ${
                  simHorizon === h
                    ? 'border-[#0B1220] bg-[#0B1220] text-white'
                    : 'border-slate-300 bg-white text-slate-700'
                }`}
              >
                {h === 'all' ? 'Semua Horizon' : `+${h}h`}
              </button>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap gap-4 text-xs text-slate-700">
          {(
            [
              ['positions', 'Projected positions'],
              ['trajectory', 'Plume trajectory'],
              ['corridor', 'Operational corridor'],
              ['airports', 'Bandara'],
            ] as const
          ).map(([key, label]) => (
            <label key={key} className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={simLayers[key]}
                onChange={(e) => setSimLayers({ ...simLayers, [key]: e.target.checked })}
              />
              {label}
            </label>
          ))}
        </div>

        <PlumeImpactMap
          result={matchingSimulationResult}
          resultId={1}
          selectedHorizon={simHorizon}
          layers={simLayers}
        />
      </div>
    );
  }

  return (
    <div className="grid gap-3 lg:grid-cols-[1fr_320px]">
      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="inline-flex items-center gap-2 text-xl font-bold">Ash Dispersion Map <DataSourceBadge status="frontend_demo" /></h1>
          <HorizonToggle value={a.horizon} onChange={a.setHorizon} />
        </div>
        {activeVolcano && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            <span>
              Gunung aktif: <b>{activeVolcano.name} ({activeVolcano.code})</b> — simulasi backend belum dijalankan untuk gunung ini.
            </span>
            <Link to="/simulation" className="font-semibold underline">Jalankan di Simulation Center</Link>
          </div>
        )}
        <div className="h-[62vh] min-h-[360px] overflow-hidden rounded-xl border border-slate-200">
          <AshMap analysis={a.analysis} volcano={a.scenario?.volcano} volcanoes={a.volcanoes} airports={a.airports} boundaries={a.boundaries} horizon={a.horizon} layers={layers} pin={pin} onSelectVolcano={a.selectVolcano} />
        </div>
        {!a.analysis && <NoAnalysis reason={!a.scenario ? 'loading' : a.scenario.status === 'no-wind' ? 'no-wind' : 'no-report'} />}
      </div>
      <div className="space-y-3">
        <Card title="Layers">
          <div className="space-y-1.5 text-sm">{(Object.keys(layers) as (keyof Layers)[]).map((k) => (
            <label key={k} className="flex items-center gap-2"><input type="checkbox" checked={layers[k]} onChange={(e) => setLayers({ ...layers, [k]: e.target.checked })} />{LAYER_LABEL[k]}</label>))}</div>
        </Card>
        <Card title="Selected volcano & wind"><LiveImpactPanel analysis={a.analysis} scenario={a.scenario} horizon={a.horizon} /></Card>
        <Card title="Legend">
          <ul className="space-y-1 text-xs text-slate-600">
            {layers.plume && <li><span className="mr-2 inline-block h-3 w-5 rounded-sm bg-red-500/40 ring-1 ring-red-700" />Estimated ash area (outer bands = later hours)</li>}
            {layers.areas && <li>▲ HIGH · ◆ MEDIUM · ● LOW shown as coloured dots (red / amber / green)</li>}
            {layers.wind && <li>↗ Arrow = direction ash moves</li>}
            {layers.boundaries && !a.boundaries && <li className="text-amber-700">Boundary data is unavailable.</li>}
          </ul>
          <p className="mt-2 text-[11px] text-slate-400">Estimate only. Not an official warning.</p>
        </Card>
      </div>
    </div>
  );
}
