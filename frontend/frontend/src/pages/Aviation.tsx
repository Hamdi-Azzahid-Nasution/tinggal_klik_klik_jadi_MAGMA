import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Card, DataSourceBadge, PageTitle } from '../components/ui';
import { useApp } from '../context/AppContext';
import { useScenario } from '../context/ScenarioContext';
import { resolveSimulationDataSourceStatus } from '../lib/dataSource';
import { fmtKm } from '../lib/format';
import { airportService } from '../services';

export default function Aviation() {
  const a = useApp();
  const { activeVolcano, matchingSimulationResult, dataMode } = useScenario();
  const sourceMeta = resolveSimulationDataSourceStatus({ result: matchingSimulationResult, dataMode });
  const [horizon, setHorizon] = useState<1 | 2 | 3>(3);
  const [sel, setSel] = useState<string | null>(null);

  const gisCompleted = matchingSimulationResult?.gis_analysis.status === 'completed';
  const activeGisHorizon = gisCompleted
    ? matchingSimulationResult.gis_analysis.results.find((r) => r.forecast_horizon_hours === horizon) ??
      matchingSimulationResult.gis_analysis.results[matchingSimulationResult.gis_analysis.results.length - 1]
    : null;

  const backendAirports = activeGisHorizon?.gis_result.airports ?? [];
  const selectedBackendAirport =
    backendAirports.find((ap) => (ap.ident || ap.iata_code || ap.name) === sel) ?? null;

  return (
    <>
      <PageTitle
        title="Aviation Risk Monitoring"
        sub="Pemeriksaan irisan geometris koridor proyeksi terhadap bandara Jawa Timur (bukan status penutupan bandara)."
      />

      {!matchingSimulationResult ? (
        <div className="space-y-4">
          <Card>
            <div className="space-y-2 text-sm text-slate-700">
              {activeVolcano ? (
                <p>
                  Gunung aktif: <b>{activeVolcano.name} ({activeVolcano.code})</b>. Simulasi backend belum dijalankan untuk gunung ini.
                </p>
              ) : (
                <p>Belum ada gunung aktif pada skenario. Pilih gunung dan jalankan simulasi di Simulation Center.</p>
              )}
              <Link to="/simulation" className="inline-block rounded-lg bg-[#0B1220] px-4 py-2 text-xs font-medium text-white">
                Buka Simulation Center
              </Link>
            </div>
          </Card>

          <Card title="Daftar Referensi Bandara Jawa Timur" action={<DataSourceBadge status="frontend_demo" />}>
            <p className="mb-2 text-xs text-slate-500">
              Data referensi lokal ({a.airports.length} bandara). Jalankan simulasi dengan koridor aktif untuk melihat analisis irisan GIS backend.
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs text-slate-500">
                  <tr>
                    <th className="py-1 pr-3">Airport</th>
                    <th className="pr-3">Code</th>
                    <th>Municipality</th>
                  </tr>
                </thead>
                <tbody>
                  {a.airports.map((ap) => (
                    <tr key={ap.ident} className="border-t border-slate-100">
                      <td className="py-2 pr-3 font-medium">{ap.name}</td>
                      <td className="pr-3">{ap.iata_code ?? ap.ident}</td>
                      <td className="text-slate-600">{ap.municipality}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      ) : !gisCompleted ? (
        <Card
          title={`Analisis Bandara: ${matchingSimulationResult.plume.volcano.name} (${matchingSimulationResult.plume.volcano.code})`}
          action={<DataSourceBadge meta={sourceMeta} />}
        >
          <p className="text-sm text-amber-800">
            Koridor operasional tidak dibuat pada simulasi terakhir, sehingga irisan geometris bandara belum dihitung oleh GIS backend.
          </p>
          <Link to="/simulation" className="mt-3 inline-block rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium">
            Aktifkan Koridor di Simulation Center
          </Link>
        </Card>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm text-slate-700">
              <DataSourceBadge meta={sourceMeta} />
              <span>
                <b>{backendAirports.length}</b> bandara dianalisis ·{' '}
                <b>{backendAirports.filter((x) => x.in_ash_polygon).length}</b> overlap pada +{horizon}h
              </span>
            </div>
            <div className="flex gap-1.5 text-xs">
              {([1, 2, 3] as const).map((h) => (
                <button
                  key={h}
                  type="button"
                  onClick={() => setHorizon(h)}
                  className={`rounded-md border px-2.5 py-1 font-medium ${
                    horizon === h ? 'border-[#0B1220] bg-[#0B1220] text-white' : 'border-slate-300 bg-white text-slate-700'
                  }`}
                >
                  +{h}h
                </button>
              ))}
            </div>
          </div>

          <div className="grid gap-4 xl:grid-cols-[1fr_360px]">
            <Card>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-slate-500">
                    <tr>
                      <th className="py-1 pr-3">Airport</th>
                      <th className="pr-3">Code</th>
                      <th className="pr-3">Distance from source</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {backendAirports.map((ap) => {
                      const key = ap.ident || ap.iata_code || ap.name;
                      return (
                        <tr
                          key={key}
                          onClick={() => setSel(key)}
                          className={`cursor-pointer border-t border-slate-100 hover:bg-slate-50 ${sel === key ? 'bg-sky-50' : ''}`}
                        >
                          <td className="py-2 pr-3 font-medium">{ap.name}</td>
                          <td className="pr-3">{ap.iata_code ?? ap.ident ?? '—'}</td>
                          <td className="pr-3 tabular-nums">{fmtKm(ap.distance_to_source_km)}</td>
                          <td>
                            <span
                              className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                                ap.in_ash_polygon ? 'bg-red-50 text-red-700' : 'bg-slate-100 text-slate-600'
                              }`}
                            >
                              {ap.in_ash_polygon ? 'Overlaps corridor' : 'No overlap in model'}
                            </span>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card title="Airport detail">
              {selectedBackendAirport ? (
                <div className="space-y-2 text-sm">
                  <div className="text-base font-semibold">
                    {selectedBackendAirport.name} ({selectedBackendAirport.iata_code ?? selectedBackendAirport.ident ?? '—'})
                  </div>
                  <div className="text-slate-500">{selectedBackendAirport.municipality ?? '—'}</div>
                  <p className="font-medium">
                    {selectedBackendAirport.in_ash_polygon
                      ? 'Beririsan secara geometris dengan koridor proyeksi.'
                      : 'Tidak ditemukan irisan geometris dengan koridor proyeksi.'}
                  </p>
                  <dl className="grid grid-cols-2 gap-2 tabular-nums">
                    <div>
                      <dt className="text-xs text-slate-500">Distance from source</dt>
                      <dd>{fmtKm(selectedBackendAirport.distance_to_source_km)}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-500">Distance to polygon</dt>
                      <dd>{fmtKm(selectedBackendAirport.distance_to_plume_km)}</dd>
                    </div>
                    <div className="col-span-2">
                      <dt className="text-xs text-slate-500">VONA reference (demo)</dt>
                      <dd>{airportService.vonaRef(selectedBackendAirport.iata_code ?? null) ?? '—'}</dd>
                    </div>
                  </dl>
                </div>
              ) : (
                <p className="text-sm text-slate-500">Pilih bandara pada tabel untuk melihat detail hasil GIS backend.</p>
              )}
              <p className="mt-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-900">
                Hasil ini hanya menunjukkan irisan geometris pada model. Bukan status penutupan bandara atau keselamatan penerbangan resmi.
              </p>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
