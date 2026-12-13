import { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import AshMap, { DEFAULT_LAYERS, type Layers } from '../components/AshMap';
import { Card, HorizonToggle, NoAnalysis } from '../components/ui';
import { LiveImpactPanel } from '../components/panels';
import { useApp } from '../context/AppContext';

const LAYER_LABEL: Record<keyof Layers, string> = { plume: 'Dispersion polygon', volcanoes: 'Volcanoes', airports: 'Airports', boundaries: 'Administrative boundaries (regency/city)', wind: 'Wind arrows', areas: 'Affected areas' };

export default function MapPage() {
  const a = useApp();
  const [layers, setLayers] = useState<Layers>(DEFAULT_LAYERS);
  const [q] = useSearchParams();
  const lat = parseFloat(q.get('lat') ?? ''), lng = parseFloat(q.get('lng') ?? '');
  const pin = isFinite(lat) && isFinite(lng) ? { pos: [lat, lng] as [number, number], label: q.get('label') ?? 'Selected location' } : null;

  return (
    <div className="grid gap-3 lg:grid-cols-[1fr_320px]">
      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-bold">Ash Dispersion Map</h1>
          <HorizonToggle value={a.horizon} onChange={a.setHorizon} />
        </div>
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
