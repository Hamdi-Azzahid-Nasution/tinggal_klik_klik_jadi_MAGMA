import { useEffect, useState } from 'react';
import { Card, PageTitle } from '../components/ui';
import { DATA_SOURCE } from '../services';
import { API_BASE_URL } from '../services/plumeImpactService';
import { useApp } from '../context/AppContext';
import { useScenario } from '../context/ScenarioContext';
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
  const { activeVolcano, matchingSimulationResult } = useScenario();
  const [magmaStatus, setMagmaStatus] = useState<{ mode: string; auth_status: string; has_valid_token?: boolean } | null>(null);
  const [backendReachable, setBackendReachable] = useState<boolean | null>(null);

  useEffect(() => {
    fetch(`${API_BASE_URL}/api/magma/status`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && typeof d.mode === 'string') {
          setBackendReachable(true);
          setMagmaStatus({
            mode: d.mode,
            auth_status: String(d.auth_status ?? ''),
            has_valid_token: Boolean(d.has_valid_token),
          });
        } else {
          setBackendReachable(false);
        }
      })
      .catch(() => {
        setBackendReachable(false);
      });
  }, []);

  const volcanoSimSource = matchingSimulationResult?.plume.volcano.source_mode;
  const magmaBadgeStatus = !backendReachable
    ? 'UNAVAILABLE'
    : volcanoSimSource === 'snapshot' || magmaStatus?.mode === 'snapshot'
      ? 'OFFLINE SNAPSHOT'
      : magmaStatus?.mode === 'live'
        ? magmaStatus.auth_status === 'live_auth_failed'
          ? 'UNAVAILABLE'
          : 'LIVE AVAILABLE'
        : 'MOCK MODE';

  const weatherSource = matchingSimulationResult?.plume.weather_metadata.weather_source_mode;
  const weatherBadgeStatus =
    weatherSource === 'live'
      ? 'LIVE AVAILABLE'
      : weatherSource === 'mock'
        ? 'MOCK MODE'
        : backendReachable
          ? 'NOT VERIFIED (RUN SIMULATION)'
          : 'UNAVAILABLE';

  const componentStatuses = [
    {
      n: 'MAGMA (PVMBG Open API v2)',
      s: magmaBadgeStatus,
      note:
        magmaStatus?.mode === 'live'
          ? `Mode live (${magmaStatus.auth_status})`
          : magmaStatus?.mode === 'mock'
            ? 'Backend berjalan pada MAGMA_MODE=mock'
            : 'Backend tidak terjangkau',
    },
    {
      n: 'Open-Meteo Weather API',
      s: weatherBadgeStatus,
      note:
        weatherSource === 'live'
          ? 'Data cuaca berasal dari Open-Meteo live'
          : weatherSource === 'mock'
            ? 'Backend memakai WEATHER_MODE=mock pada simulasi aktif'
            : 'Status aktual cuaca ditentukan per eksekusi simulasi',
    },
    {
      n: 'Open-Meteo Air Quality API',
      s: 'NOT INTEGRATED IN SIMULATION',
      note: 'Halaman frontend menggunakan estimasi demo; tidak dipakai sebagai input Plume Engine',
    },
    {
      n: 'Dataset GIS Lokal (Bandara & Wilayah)',
      s: backendReachable ? 'CONNECTED' : 'UNAVAILABLE',
      note: 'data/raw/bandara_jatim.json, data/raw/jatim.geojson, data/raw/batas_kecamatan_jatim.geojson',
    },
    {
      n: 'Plume Engine (Simple Advection)',
      s: backendReachable ? 'CONNECTED' : 'UNAVAILABLE',
      note: 'FastAPI POST /api/plume/ash-impact (piecewise_hourly_simple_advection)',
    },
  ];

  return (
    <>
      <PageTitle title="Data Sources & Disclaimer" sub={`Data Sources: ${DATA_SOURCE.label} · Last Updated ${fmtWIB(lastUpdated?.toISOString())}`} />
      <div className="space-y-4">
        <Card title="Status Komponen & Sumber Data">
          <div className="mb-3 text-xs text-slate-600">
            Active Scenario: <b>{activeVolcano ? `${activeVolcano.name} (${activeVolcano.code})` : 'Belum dipilih'}</b>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-slate-500">
                <tr>
                  <th className="py-1 pr-3">Component / Source</th>
                  <th className="pr-3">Status</th>
                  <th>Note</th>
                </tr>
              </thead>
              <tbody>
                {componentStatuses.map((c) => (
                  <tr key={c.n} className="border-t border-slate-100 align-top">
                    <td className="py-2 pr-3 font-medium">{c.n}</td>
                    <td className="pr-3">
                      <span
                        className={`rounded px-1.5 py-0.5 text-xs font-semibold ${
                          c.s === 'LIVE AVAILABLE' || c.s === 'CONNECTED'
                            ? 'bg-emerald-100 text-emerald-800'
                            : c.s === 'UNAVAILABLE'
                              ? 'bg-red-100 text-red-700'
                              : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {c.s}
                      </span>
                    </td>
                    <td className="text-slate-600">{c.note}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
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
