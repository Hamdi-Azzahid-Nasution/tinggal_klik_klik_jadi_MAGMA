import { Card, PageTitle } from '../components/ui';
import { DATA_SOURCE } from '../services';
import { useApp } from '../context/AppContext';
import { fmtWIB } from '../lib/format';

const SOURCES = [
  { n: 'MAGMA Indonesia (eruption reports, VONA)', s: 'Not connected', note: 'Mock service' },
  { n: 'Open-Meteo Weather API (wind per pressure level)', s: 'Not connected', note: 'Mock service' },
  { n: 'Open-Meteo Air Quality API (PM10, PM2.5)', s: 'Not connected', note: 'Mock service. Values are model estimates, not station measurements' },
  { n: 'Administrative boundaries (GeoJSON)', s: 'Static file', note: 'Regency/city level from repository data/raw/jatim.geojson, simplified. Sub-district boundaries not yet integrated' },
  { n: 'Airport coordinates', s: 'Static file', note: 'From repository data/raw/bandara_jatim.json. To be verified against an authoritative source' },
];
const OPEN = [
  'A1/A2: pressure level for 4–5 km and exact boundaries (2 km, 5 km) — prototype uses 700 hPa for 2–5 km.',
  'A3/A4/A5: classification overlap rule, PM10 as standalone trigger, and +3 h without PM10 — prototype uses highest level, PM10 standalone, UNKNOWN.',
  'A7: ETA unit and zero-wind behaviour — prototype shows minutes and “—”.',
  'A8/A9: airport buffer and VONA code list.',
];

export default function Sources() {
  const { lastUpdated } = useApp();
  return (
    <>
      <PageTitle title="Data Sources & Disclaimer" sub={`Data Sources: ${DATA_SOURCE.label} · Last Updated ${fmtWIB(lastUpdated?.toISOString())}`} />
      <div className="space-y-4">
        <Card title="Sources and status">
          <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-xs text-slate-500"><tr><th className="py-1 pr-3">Source</th><th className="pr-3">Status</th><th>Note</th></tr></thead>
            <tbody>{SOURCES.map((s) => <tr key={s.n} className="border-t border-slate-100 align-top"><td className="py-2 pr-3 font-medium">{s.n}</td><td className="pr-3"><span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs font-semibold text-amber-800">{s.s}</span></td><td className="text-slate-600">{s.note}</td></tr>)}</tbody></table></div>
        </Card>
        <Card title="Method">
          <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
            <li>Rule-based geometry; no physical atmospheric transport model and no machine learning.</li>
            <li>Ash moves toward (wind direction + 180°) mod 360. Plume length = wind speed × hours, minimum 8 km; maximum half-width ≈ 34% of length.</li>
            <li>Pressure level from ash column: &lt; 2 km → 850 hPa; 2–5 km → 700 hPa; &gt; 5 km → 500 hPa. Wind is assumed uniform over the horizon.</li>
            <li>ETA = distance from source ÷ wind speed (straight line, constant wind). Not an official time estimate.</li>
            <li>Exposure: HIGH = inside +1 h or PM10 &gt; 150; MEDIUM = inside +2 h or PM10 51–150; LOW = inside +3 h and PM10 ≤ 50. These are project rules, not an official standard. LOW does not mean safe.</li>
          </ul>
        </Card>
        <Card title="Open decisions (need domain confirmation)"><ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{OPEN.map((o) => <li key={o}>{o}</li>)}</ul></Card>
        <Card title="Disclaimer">
          <p className="text-sm text-slate-700"><b>EN.</b> Volcanic ash dispersion shown is an estimate based on atmospheric wind-vector modelling and public data. It is not an official warning and does not replace information or instructions from PVMBG, BMKG, BPBD, or other authorities. Airport results are geographic overlap only, not operational status.</p>
          <p className="mt-2 text-sm text-slate-700"><b>ID.</b> Informasi sebaran abu vulkanik yang ditampilkan merupakan estimasi berbasis pemodelan vektor angin atmosfer dan data publik. Informasi ini bukan peringatan resmi dan tidak menggantikan informasi maupun instruksi dari PVMBG, BMKG, BPBD, atau otoritas terkait.</p>
        </Card>
      </div>
    </>
  );
}
