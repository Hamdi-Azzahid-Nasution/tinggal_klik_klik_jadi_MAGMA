import { Link } from 'react-router-dom';
import { Card, DataSourceBadge, HorizonToggle, PageTitle, Skeleton } from '../components/ui';
import AshMap from '../components/AshMap';
import PlumeImpactMap from '../components/PlumeImpactMap';
import { useApp } from '../context/AppContext';
import { useScenario } from '../context/ScenarioContext';
import { formatSourceMode, resolveSimulationDataSourceStatus } from '../lib/dataSource';
import type { Volcano } from '../types';

export default function Overview() {
  const a = useApp();
  const { activeVolcano, simulationInput, matchingSimulationResult, dataMode } = useScenario();
  const { horizon, setHorizon } = a;
  const sourceMeta = resolveSimulationDataSourceStatus({ result: matchingSimulationResult, dataMode });

  if (a.status === 'loading') {
    return (
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-24" />
        ))}
        <Skeleton className="h-96 sm:col-span-2 xl:col-span-4" />
      </div>
    );
  }

  const matchedAppVolcano = activeVolcano
    ? a.volcanoes.find(
        (v) =>
          v.name.toLowerCase() === activeVolcano.name.toLowerCase() ||
          v.id.toLowerCase() === activeVolcano.code.toLowerCase(),
      )
    : undefined;

  const volcanoLat = activeVolcano?.latitude ?? matchedAppVolcano?.lat ?? null;
  const volcanoLon = activeVolcano?.longitude ?? matchedAppVolcano?.lng ?? null;

  const previewVolcano: Volcano | undefined =
    activeVolcano && volcanoLat !== null && volcanoLon !== null
      ? {
          id: activeVolcano.code,
          name: activeVolcano.name,
          region: activeVolcano.province ?? matchedAppVolcano?.region ?? 'Jawa Timur',
          lat: volcanoLat,
          lng: volcanoLon,
          report: null,
          history: [],
        }
      : undefined;

  const gis = matchingSimulationResult?.gis_analysis;
  const gisCompleted = gis?.status === 'completed';
  const activeGisHorizon = gisCompleted
    ? gis.results.find((r) => r.forecast_horizon_hours === horizon) ?? gis.results[gis.results.length - 1]
    : null;

  const activeProjection = matchingSimulationResult
    ? matchingSimulationResult.plume.projections.find((p) => p.forecast_horizon_hours === horizon) ??
      matchingSimulationResult.plume.projections[matchingSimulationResult.plume.projections.length - 1]
    : null;

  const districtAnalysisRan =
    Boolean(activeGisHorizon) &&
    (simulationInput?.includeDistricts === true ||
      Boolean(
        activeGisHorizon?.gis_result.dataset_sources?.districts &&
          activeGisHorizon.gis_result.dataset_sources.districts !== 'not_requested',
      ));

  const airHits = activeGisHorizon
    ? activeGisHorizon.gis_result.airports.filter((ap) => ap.in_ash_polygon).length
    : null;
  const airTotal = activeGisHorizon ? activeGisHorizon.gis_result.airports.length : null;
  const districtHits =
    districtAnalysisRan && activeGisHorizon ? activeGisHorizon.gis_result.districts_summary.length : null;

  const colHeight =
    simulationInput?.eruptionColumnHeightM ??
    matchingSimulationResult?.plume.plume_input.eruption_column_height_m_agl ??
    null;
  const halfWidth =
    simulationInput?.corridorHalfWidthM ?? matchingSimulationResult?.geometry.corridor_half_width_m ?? null;

  const volcanoMode = matchingSimulationResult?.plume.volcano.source_mode;
  const weatherMode = matchingSimulationResult?.plume.weather_metadata.weather_source_mode;

  return (
    <>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <PageTitle
          title="Overview Dashboard"
          sub="Ringkasan skenario aktif gunung berapi dan hasil proyeksi plume + analisis GIS backend."
        />
        <DataSourceBadge meta={sourceMeta} />
      </div>

      {/* 4 Summary Cards + VONA */}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <Card>
          <div className="text-xs text-slate-500">Active Volcano</div>
          {activeVolcano ? (
            <>
              <div className="mt-1 text-lg font-bold text-slate-900">
                {activeVolcano.name} ({activeVolcano.code})
              </div>
              <div className="text-xs text-slate-500">
                {activeVolcano.province ?? matchedAppVolcano?.region ?? 'Jawa Timur'}
                {activeVolcano.elevation_m != null ? ` · ${activeVolcano.elevation_m} m` : ''}
              </div>
            </>
          ) : (
            <>
              <div className="mt-1 text-lg font-bold text-slate-400">Belum dipilih</div>
              <Link to="/simulation" className="text-xs font-medium text-sky-700 underline">
                Pilih di Simulation Center
              </Link>
            </>
          )}
        </Card>

        <Card>
          <div className="text-xs text-slate-500">Simulation Summary</div>
          {matchingSimulationResult ? (
            <>
              <div className="mt-1 text-lg font-bold tabular-nums text-slate-900">
                {colHeight ?? '—'} m AGL · {matchingSimulationResult.plume.plume_input.pressure_level_hpa} hPa
              </div>
              <div className="text-xs text-slate-500">
                Gunung: {formatSourceMode(volcanoMode)} · Cuaca: {formatSourceMode(weatherMode)} · Koridor:{' '}
                {halfWidth != null ? `${halfWidth} m` : 'nonaktif'}
              </div>
            </>
          ) : (
            <>
              <div className="mt-1 text-sm font-semibold text-slate-500">Simulasi belum dijalankan</div>
              <Link to="/simulation" className="text-xs font-medium text-sky-700 underline">
                Jalankan di Simulation Center
              </Link>
            </>
          )}
        </Card>

        <Card>
          <div className="text-xs text-slate-500">Potentially Affected Areas</div>
          {!matchingSimulationResult ? (
            <>
              <div className="mt-1 text-lg font-bold text-slate-400">Tidak tersedia</div>
              <div className="text-xs text-slate-500">Simulasi belum dijalankan</div>
            </>
          ) : !gisCompleted || !districtAnalysisRan ? (
            <>
              <div className="mt-1 text-lg font-bold text-slate-700">Belum dianalisis</div>
              <div className="text-xs text-slate-500">
                {!gisCompleted ? 'Koridor operasional nonaktif' : 'Analisis kecamatan tidak diaktifkan'}
              </div>
            </>
          ) : (
            <>
              <div className="mt-1 text-2xl font-bold tabular-nums text-slate-900">{districtHits}</div>
              <div className="text-xs text-slate-500">kecamatan beririsan pada +{horizon}h (GIS backend)</div>
            </>
          )}
        </Card>

        <Card>
          <div className="text-xs text-slate-500">Airports within Estimated Dispersion</div>
          {!matchingSimulationResult ? (
            <>
              <div className="mt-1 text-lg font-bold text-slate-400">Tidak tersedia</div>
              <div className="text-xs text-slate-500">Simulasi belum dijalankan</div>
            </>
          ) : !gisCompleted ? (
            <>
              <div className="mt-1 text-lg font-bold text-slate-700">Belum dianalisis</div>
              <div className="text-xs text-slate-500">Aktifkan koridor untuk analisis GIS</div>
            </>
          ) : (
            <>
              <div className="mt-1 text-2xl font-bold tabular-nums text-slate-900">
                {airHits} / {airTotal}
              </div>
              <div className="text-xs text-slate-500">
                beririsan koridor pada +{horizon}h (bukan status penutupan bandara)
              </div>
            </>
          )}
        </Card>

        <Card>
          <div className="text-xs text-slate-500">Latest VONA Alert Level</div>
          <div className="mt-1 text-base font-bold text-slate-700">VONA tidak tersedia</div>
          <div className="text-xs text-slate-500">
            Endpoint backend aktif belum menyediakan status VONA per gunung.
          </div>
        </Card>
      </div>

      {/* Map Preview + Simulation Impact Panel & Exposure Summary */}
      <div className="mt-4 grid gap-4 xl:grid-cols-[1fr_340px]">
        <Card
          title="Ash Dispersion Map Preview"
          action={<HorizonToggle value={horizon} onChange={setHorizon} />}
        >
          {matchingSimulationResult ? (
            <PlumeImpactMap
              result={matchingSimulationResult}
              resultId={1}
              selectedHorizon={horizon}
              layers={{ positions: true, trajectory: true, corridor: true, airports: true }}
            />
          ) : previewVolcano ? (
            <div className="space-y-2">
              <div className="h-[380px] overflow-hidden rounded-xl border border-slate-200">
                <AshMap
                  analysis={null}
                  volcano={previewVolcano}
                  volcanoes={[previewVolcano]}
                  airports={[]}
                  boundaries={null}
                  horizon={horizon}
                  layers={{ plume: false, volcanoes: true, airports: false, boundaries: false, wind: false, areas: false }}
                />
              </div>
              <div className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
                Menampilkan posisi gunung aktif <b>{previewVolcano.name} ({activeVolcano?.code})</b>. Hasil proyeksi plume
                belum tersedia hingga simulasi dijalankan di Simulation Center.
              </div>
            </div>
          ) : (
            <div className="flex h-[320px] flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm text-slate-600">
              <p>Belum ada gunung aktif atau hasil simulasi untuk ditampilkan pada peta.</p>
              <Link to="/simulation" className="rounded-lg bg-[#0B1220] px-4 py-2 text-xs font-medium text-white">
                Buka Simulation Center
              </Link>
            </div>
          )}

          <div className="mt-3 flex flex-wrap gap-2">
            <Link to="/map" className="rounded-lg bg-[#0B1220] px-3 py-2 text-sm font-medium text-white">
              View Full Map
            </Link>
            <Link to="/impact" className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium">
              View Detailed Impact Report
            </Link>
          </div>
        </Card>

        <div className="space-y-4">
          <Card
            title="Simulation Impact Panel"
            action={<DataSourceBadge meta={sourceMeta} />}
          >
            {matchingSimulationResult ? (
              <dl className="space-y-2 text-xs">
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Gunung aktif</dt>
                  <dd className="font-semibold text-slate-900">
                    {matchingSimulationResult.plume.volcano.name} ({matchingSimulationResult.plume.volcano.code})
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Tinggi kolom</dt>
                  <dd className="font-semibold tabular-nums">
                    {matchingSimulationResult.plume.plume_input.eruption_column_height_m_agl} m AGL
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Pressure level</dt>
                  <dd className="font-semibold tabular-nums">
                    {matchingSimulationResult.plume.plume_input.pressure_level_hpa} hPa
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Sumber cuaca</dt>
                  <dd className="font-semibold">{weatherMode}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Arah &amp; jarak (+{horizon}h)</dt>
                  <dd className="font-semibold tabular-nums">
                    {activeProjection?.bearing_deg != null ? `${activeProjection.bearing_deg.toFixed(0)}°` : 'Stasioner'} ·{' '}
                    {activeProjection ? `${(activeProjection.distance_m / 1000).toFixed(1)} km` : '—'}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Bandara beririsan (+{horizon}h)</dt>
                  <dd className="font-semibold tabular-nums">{airHits ?? 'Belum dianalisis'}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Kecamatan terdampak (+{horizon}h)</dt>
                  <dd className="font-semibold tabular-nums">{districtHits ?? 'Belum dianalisis'}</dd>
                </div>
              </dl>
            ) : (
              <div className="space-y-2 text-xs text-slate-600">
                <p>Belum ada hasil simulasi backend untuk ditampilkan.</p>
                <Link to="/simulation" className="inline-block font-medium text-sky-700 underline">
                  Jalankan simulasi di Simulation Center
                </Link>
              </div>
            )}
          </Card>

          <Card title="Exposure Summary">
            <div className="space-y-2 text-xs text-slate-600">
              <p className="font-medium text-slate-800">Klasifikasi risiko (HIGH / MEDIUM / LOW) belum tersedia dari backend.</p>
              <p>
                Backend GIS hanya menghasilkan irisan geometris koridor terhadap bandara dan rasio luas terdampak kecamatan.
                Gunakan halaman <Link to="/impact" className="underline">Impact &amp; Air Quality</Link> untuk rincian GIS.
              </p>
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
