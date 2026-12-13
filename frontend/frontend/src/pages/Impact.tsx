import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Card, DataSourceBadge, PageTitle } from '../components/ui';
import { useScenario } from '../context/ScenarioContext';
import { formatSourceMode, resolveSimulationDataSourceStatus } from '../lib/dataSource';

export default function Impact() {
  const { activeVolcano, simulationInput, matchingSimulationResult, dataMode } = useScenario();
  const sourceMeta = resolveSimulationDataSourceStatus({ result: matchingSimulationResult, dataMode });
  const [horizon, setHorizon] = useState<1 | 2 | 3>(3);

  const gis = matchingSimulationResult?.gis_analysis;
  const activeGisHorizon =
    gis && gis.status === 'completed'
      ? gis.results.find((r) => r.forecast_horizon_hours === horizon) ?? gis.results[gis.results.length - 1]
      : null;

  const districtAnalysisRan =
    Boolean(activeGisHorizon) &&
    (simulationInput?.includeDistricts === true ||
      Boolean(
        activeGisHorizon?.gis_result.dataset_sources?.districts &&
          activeGisHorizon.gis_result.dataset_sources.districts !== 'not_requested',
      ));

  return (
    <>
      <PageTitle
        title="Impact & Air Quality (GIS)"
        sub="Hasil irisan geometris bandara dan wilayah kecamatan dari backend GIS engine."
      />

      {!matchingSimulationResult ? (
        <Card>
          <div className="space-y-2 text-sm text-slate-700">
            {activeVolcano ? (
              <p>
                Gunung aktif: <b>{activeVolcano.name} ({activeVolcano.code})</b>. Simulasi backend belum dijalankan untuk gunung ini.
              </p>
            ) : (
              <p>Belum ada skenario gunung berapi aktif. Pilih gunung dan jalankan simulasi di Simulation Center.</p>
            )}
            <Link to="/simulation" className="inline-block rounded-lg bg-[#0B1220] px-4 py-2 text-xs font-medium text-white">
              Buka Simulation Center
            </Link>
          </div>
        </Card>
      ) : gis?.status !== 'completed' ? (
        <Card
          title={`Analisis GIS: ${matchingSimulationResult.plume.volcano.name} (${matchingSimulationResult.plume.volcano.code})`}
          action={<DataSourceBadge meta={sourceMeta} />}
        >
          <p className="text-sm text-amber-800">
            {gis?.status === 'skipped_width_not_provided'
              ? 'Analisis GIS tidak dijalankan karena koridor operasional tidak diaktifkan pada simulasi terakhir.'
              : 'Analisis GIS tidak dijalankan karena plume stasioner (tanpa perpindahan horizontal).'}
          </p>
          <Link to="/simulation" className="mt-3 inline-block rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium">
            Ubah Parameter di Simulation Center
          </Link>
        </Card>
      ) : (
        <div className="space-y-4">
          <Card
            title={`Ringkasan Dampak GIS: ${matchingSimulationResult.plume.volcano.name} (${matchingSimulationResult.plume.volcano.code})`}
            action={<DataSourceBadge meta={sourceMeta} />}
          >
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
              <span>
                Volcano: {formatSourceMode(matchingSimulationResult.plume.volcano.source_mode)} · Weather:{' '}
                {formatSourceMode(matchingSimulationResult.plume.weather_metadata.weather_source_mode)} · Pressure level:{' '}
                {matchingSimulationResult.plume.plume_input.pressure_level_hpa} hPa
              </span>
              <div className="flex gap-1.5">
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

            {activeGisHorizon && (
              <div className="grid gap-4 lg:grid-cols-2">
                <div>
                  <h3 className="mb-2 text-sm font-semibold text-slate-800">
                    Bandara (+{activeGisHorizon.forecast_horizon_hours}h)
                  </h3>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-200 text-slate-500">
                        <tr>
                          <th className="py-1.5 pr-3">Bandara</th>
                          <th className="py-1.5 pr-3">Irisan</th>
                          <th className="py-1.5">Jarak ke Sumber</th>
                        </tr>
                      </thead>
                      <tbody>
                        {activeGisHorizon.gis_result.airports.map((ap, i) => (
                          <tr key={`${ap.ident ?? ap.name}-${i}`} className="border-b border-slate-100">
                            <td className="py-1.5 pr-3 font-medium">
                              {ap.name} ({ap.iata_code || ap.ident || '—'})
                            </td>
                            <td className="py-1.5 pr-3">
                              {ap.in_ash_polygon ? (
                                <span className="font-semibold text-red-700">Ya (overlap)</span>
                              ) : (
                                <span className="text-slate-500">Tidak</span>
                              )}
                            </td>
                            <td className="py-1.5 tabular-nums">
                              {typeof ap.distance_to_source_km === 'number' ? `${ap.distance_to_source_km.toFixed(1)} km` : '—'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div>
                  <h3 className="mb-2 text-sm font-semibold text-slate-800">
                    Kecamatan (+{activeGisHorizon.forecast_horizon_hours}h)
                  </h3>
                  {!districtAnalysisRan ? (
                    <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                      Analisis kecamatan tidak dijalankan pada simulasi ini.
                    </p>
                  ) : activeGisHorizon.gis_result.districts_summary.length === 0 ? (
                    <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
                      Tidak ditemukan irisan geometris dengan kecamatan pada horizon ini.
                    </p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-slate-200 text-slate-500">
                          <tr>
                            <th className="py-1.5 pr-3">Kecamatan</th>
                            <th className="py-1.5 pr-3">Kab/Kota</th>
                            <th className="py-1.5">Rasio Terdampak</th>
                          </tr>
                        </thead>
                        <tbody>
                          {activeGisHorizon.gis_result.districts_summary.map((d, i) => (
                            <tr key={`${d.kab_kota}-${d.kecamatan}-${i}`} className="border-b border-slate-100">
                              <td className="py-1.5 pr-3 font-medium">{d.kecamatan}</td>
                              <td className="py-1.5 pr-3 text-slate-600">{d.kab_kota}</td>
                              <td className="py-1.5 tabular-nums">{d.rasio_terdampak_pct.toFixed(1)}%</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </>
  );
}
