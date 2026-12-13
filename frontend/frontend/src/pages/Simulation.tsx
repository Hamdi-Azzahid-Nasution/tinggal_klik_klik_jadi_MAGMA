import { useCallback, useEffect, useRef, useState } from 'react';
import { Card, DataSourceBadge, PageTitle } from '../components/ui';
import PlumeImpactMap, { type PlumeMapLayers } from '../components/PlumeImpactMap';
import { useScenario } from '../context/ScenarioContext';
import {
  formatSourceMode,
  resolveSimulationDataSourceStatus,
  resolveVolcanoFeedStatus,
} from '../lib/dataSource';
import {
  fetchBackendVolcanoesWithMeta,
  PlumeImpactApiError,
  runPlumeAshImpact,
  type BackendVolcanoOption,
  type PlumeImpactRequest,
} from '../services/plumeImpactService';

export interface VolcanoSelectFieldProps {
  volcanoes: BackendVolcanoOption[];
  volcanoCode: string;
  volcanoLoading: boolean;
  volcanoError: string | null;
  onChange: (code: string) => void;
  onRetry: () => void;
  inputClassName?: string;
}

export function VolcanoSelectField({
  volcanoes,
  volcanoCode,
  volcanoLoading,
  volcanoError,
  onChange,
  onRetry,
  inputClassName = 'min-h-10 w-full rounded-lg border border-slate-300 px-3 text-sm bg-white',
}: VolcanoSelectFieldProps) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      Gunung Berapi
      <select
        className={`${inputClassName} mt-1`}
        value={volcanoCode}
        disabled={volcanoLoading || Boolean(volcanoError) || volcanoes.length === 0}
        onChange={(e) => onChange(e.target.value)}
      >
        {volcanoLoading && <option value="">Memuat daftar gunung berapi...</option>}
        {!volcanoLoading && volcanoError && <option value="">Gagal memuat daftar gunung berapi</option>}
        {!volcanoLoading && !volcanoError && volcanoes.length === 0 && (
          <option value="">Tidak ada data gunung berapi Jawa Timur</option>
        )}
        {volcanoes.map((v) => (
          <option key={v.code} value={v.code}>
            {v.name} ({v.code})
          </option>
        ))}
      </select>
      {volcanoError && (
        <div className="mt-1.5 flex items-center justify-between gap-2 text-xs font-normal text-red-600" role="alert">
          <span>{volcanoError}</span>
          <button
            type="button"
            onClick={onRetry}
            className="shrink-0 rounded border border-red-300 bg-white px-2 py-0.5 font-medium text-red-700 hover:bg-red-50"
          >
            Coba Lagi
          </button>
        </div>
      )}
    </label>
  );
}

export default function Simulation() {
  const {
    activeVolcano,
    simulationInput,
    matchingSimulationResult,
    setActiveVolcano,
    setSimulationInput,
    setSimulationResult,
    clearSimulationResult,
  } = useScenario();

  const [volcanoes, setVolcanoes] = useState<BackendVolcanoOption[]>([]);
  const [volcanoFeedMeta, setVolcanoFeedMeta] = useState<{
    sourceMode: string | null;
    source: string | null;
    originalSource: string | null;
    fetchedAt: string | null;
    totalCount: number;
  } | null>(null);
  const [volcanoLoading, setVolcanoLoading] = useState(true);
  const [volcanoError, setVolcanoError] = useState<string | null>(null);
  const [volcanoCode, setVolcanoCode] = useState(activeVolcano?.code ?? '');
  const [columnHeightM, setColumnHeightM] = useState(
    simulationInput?.eruptionColumnHeightM != null ? String(simulationInput.eruptionColumnHeightM) : '',
  );
  const [enableCorridor, setEnableCorridor] = useState(simulationInput?.corridorHalfWidthM != null);
  const [corridorHalfWidthM, setCorridorHalfWidthM] = useState(
    simulationInput?.corridorHalfWidthM != null ? String(simulationInput.corridorHalfWidthM) : '',
  );
  const [includeDistricts, setIncludeDistricts] = useState(simulationInput?.includeDistricts ?? false);

  const [loading, setLoading] = useState(false);
  const [validationErrors, setValidationErrors] = useState<string[]>([]);
  const [apiError, setApiError] = useState<string | null>(null);
  const [resultId, setResultId] = useState(() => (matchingSimulationResult ? 1 : 0));
  const result = matchingSimulationResult;

  const mountedRef = useRef(true);
  const activeCodeRef = useRef(activeVolcano?.code ?? '');
  activeCodeRef.current = activeVolcano?.code ?? '';

  const loadVolcanoes = useCallback(async () => {
    setVolcanoLoading(true);
    setVolcanoError(null);
    try {
      const res = await fetchBackendVolcanoesWithMeta();
      if (!mountedRef.current) return;
      setVolcanoes(res.items);
      setVolcanoFeedMeta({
        sourceMode: res.sourceMode,
        source: res.source,
        originalSource: res.originalSource,
        fetchedAt: res.fetchedAt,
        totalCount: res.totalCount,
      });
      const preferred = res.items.find((v) => v.code === activeCodeRef.current) ?? res.items[0] ?? null;
      if (preferred) {
        setVolcanoCode(preferred.code);
        if (preferred.code !== activeCodeRef.current) {
          setActiveVolcano(preferred);
        }
      } else {
        setVolcanoCode('');
      }
    } catch (err) {
      if (!mountedRef.current) return;
      setVolcanoes([]);
      setVolcanoFeedMeta(null);
      setVolcanoCode('');
      setVolcanoError(
        err instanceof PlumeImpactApiError ? err.message : 'Gagal memuat daftar gunung berapi dari backend.',
      );
    } finally {
      if (mountedRef.current) {
        setVolcanoLoading(false);
      }
    }
  }, [setActiveVolcano]);

  useEffect(() => {
    mountedRef.current = true;
    void loadVolcanoes();
    return () => {
      mountedRef.current = false;
    };
  }, [loadVolcanoes]);

  const [selectedHorizon, setSelectedHorizon] = useState<'all' | 1 | 2 | 3>('all');
  const [layers, setLayers] = useState<PlumeMapLayers>({
    positions: true,
    trajectory: true,
    corridor: true,
    airports: true,
  });

  const validateForm = (): string[] => {
    const errs: string[] = [];
    const col = Number(columnHeightM);
    if (!columnHeightM.trim() || !Number.isFinite(col) || col <= 0) {
      errs.push('Tinggi kolom erupsi (meter AGL) wajib diisi dan harus lebih besar dari 0.');
    }
    if (enableCorridor) {
      const width = Number(corridorHalfWidthM);
      if (!corridorHalfWidthM.trim() || !Number.isFinite(width) || width <= 0) {
        errs.push('Setengah lebar koridor (meter) wajib diisi dan harus lebih besar dari 0.');
      }
    }
    return errs;
  };

  const handleSubmit = async () => {
    if (loading) return;
    const errs = validateForm();
    setValidationErrors(errs);
    setApiError(null);
    if (errs.length > 0) return;

    const colHeight = Number(columnHeightM);
    const halfWidth = enableCorridor ? Number(corridorHalfWidthM) : null;
    setSimulationInput({
      eruptionColumnHeightM: colHeight,
      corridorHalfWidthM: halfWidth,
      includeDistricts,
    });

    const req: PlumeImpactRequest = {
      volcano_code: volcanoCode,
      eruption_column_height_m_agl: colHeight,
      forecast_horizons_hours: [1, 2, 3],
      include_districts: includeDistricts,
    };
    if (halfWidth !== null) {
      req.corridor_half_width_m = halfWidth;
    }

    setLoading(true);
    clearSimulationResult();
    try {
      const res = await runPlumeAshImpact(req);
      setSimulationResult(res);
      setResultId((prev) => prev + 1);
      setSelectedHorizon('all');
    } catch (err) {
      clearSimulationResult();
      if (err instanceof PlumeImpactApiError) {
        setApiError(err.message);
      } else {
        setApiError('Terjadi kesalahan tak terduga saat menjalankan proyeksi plume.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleVolcanoChange = (nextCode: string) => {
    setVolcanoCode(nextCode);
    setApiError(null);
    const nextVolcano = volcanoes.find((v) => v.code === nextCode) ?? null;
    setActiveVolcano(nextVolcano);
  };

  const handleReset = () => {
    const first = volcanoes[0] ?? null;
    setVolcanoCode(first?.code ?? '');
    setActiveVolcano(first);
    setColumnHeightM('');
    setEnableCorridor(false);
    setCorridorHalfWidthM('');
    setIncludeDistricts(false);
    setValidationErrors([]);
    setApiError(null);
    setSimulationInput(null);
    clearSimulationResult();
  };

  const activeGisHorizon =
    result && result.gis_analysis.status === 'completed'
      ? result.gis_analysis.results.find(
          (r) => r.forecast_horizon_hours === (selectedHorizon === 'all' ? 3 : selectedHorizon),
        ) ?? result.gis_analysis.results[result.gis_analysis.results.length - 1]
      : null;

  const inp = 'min-h-10 w-full rounded-lg border border-slate-300 px-3 text-sm bg-white';

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <PageTitle
          title="Proyeksi Plume & Analisis Dampak GIS"
          sub="Menjalankan proyeksi adveksi plume (+1h, +2h, +3h) dan analisis irisan koridor operasional melalui backend FastAPI."
        />
        <div className="flex flex-wrap items-center gap-2">
          <DataSourceBadge
            meta={resolveVolcanoFeedStatus({
              sourceMode: volcanoFeedMeta?.sourceMode,
              hasError: Boolean(volcanoError),
            })}
          />
          {volcanoFeedMeta?.sourceMode === 'snapshot' && (
            <span className="text-[11px] text-orange-800">
              MAGMA Open API v2 · Snapshot: {volcanoFeedMeta.fetchedAt} · {volcanoFeedMeta.totalCount} volcano records
            </span>
          )}
          {volcanoFeedMeta?.sourceMode !== 'snapshot' && volcanoFeedMeta?.fetchedAt && (
            <span className="text-[11px] text-slate-500">Fetched: {volcanoFeedMeta.fetchedAt}</span>
          )}
        </div>
      </div>

      <Card className="max-w-3xl">
        <div className="grid gap-4 sm:grid-cols-2">
          <VolcanoSelectField
            volcanoes={volcanoes}
            volcanoCode={volcanoCode}
            volcanoLoading={volcanoLoading}
            volcanoError={volcanoError}
            onChange={handleVolcanoChange}
            onRetry={() => void loadVolcanoes()}
            inputClassName={inp}
          />

          <label className="block text-sm font-medium text-slate-700">
            Tinggi Kolom Erupsi (meter AGL)
            <input
              className={`${inp} mt-1`}
              type="number"
              min="1"
              step="any"
              placeholder="Contoh: 3000"
              value={columnHeightM}
              onChange={(e) => setColumnHeightM(e.target.value)}
            />
            <span className="mt-1 block text-xs font-normal text-slate-500">
              Tinggi kolom erupsi diukur dari permukaan tanah, bukan dari permukaan laut.
            </span>
          </label>
        </div>

        <div className="mt-4 space-y-3 border-t border-slate-200 pt-4">
          <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
            <input
              type="checkbox"
              checked={enableCorridor}
              onChange={(e) => setEnableCorridor(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300"
            />
            Aktifkan Koridor Operasional (untuk analisis GIS bandara/wilayah)
          </label>

          {enableCorridor && (
            <label className="block max-w-sm text-sm font-medium text-slate-700">
              Setengah Lebar Maksimum Koridor (meter)
              <input
                className={`${inp} mt-1`}
                type="number"
                min="1"
                step="any"
                placeholder="Contoh: 5000"
                value={corridorHalfWidthM}
                onChange={(e) => setCorridorHalfWidthM(e.target.value)}
              />
              <span className="mt-1 block text-xs font-normal text-slate-500">
                Lebar maksimum dicapai pada bagian tengah lintasan (dua kali nilai yang dimasukkan) dan menyempit di
                titik sumber serta ujung lintasan. Nilai ini merupakan parameter operasional pengguna, bukan observed
                ash footprint maupun dispersion footprint.
              </span>
            </label>
          )}

          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={includeDistricts}
              onChange={(e) => setIncludeDistricts(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-slate-300"
            />
            <span>
              <span className="font-medium">Analisis wilayah administratif</span>
              <span className="block text-xs text-slate-500">
                Analisis ini dapat membutuhkan waktu lebih lama karena dataset batas kecamatan berukuran besar (~92,9 MB).
              </span>
            </span>
          </label>
        </div>

        {validationErrors.length > 0 && (
          <ul role="alert" className="mt-4 list-disc rounded-lg bg-red-50 p-3 pl-7 text-sm text-red-700">
            {validationErrors.map((e) => (
              <li key={e}>{e}</li>
            ))}
          </ul>
        )}

        {apiError && (
          <div role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {apiError}
          </div>
        )}

        <div className="mt-5 flex flex-wrap gap-2">
          <button
            type="button"
            disabled={loading || volcanoLoading || Boolean(volcanoError) || volcanoes.length === 0 || !volcanoCode}
            onClick={handleSubmit}
            className="rounded-lg bg-[#0B1220] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            {loading ? 'Memproses Proyeksi...' : 'Jalankan Proyeksi'}
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={handleReset}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium"
          >
            Reset
          </button>
        </div>
      </Card>

      {result && (
        <div className="space-y-6">
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="flex flex-wrap items-center gap-2 text-base font-semibold text-slate-900">
                  <span>
                    Peta Proyeksi: {result.plume.volcano.name} ({result.plume.volcano.code})
                  </span>
                  <DataSourceBadge
                    meta={resolveSimulationDataSourceStatus({
                      result,
                      hasError: Boolean(apiError),
                      dataMode: 'api',
                    })}
                  />
                </h2>
                <p className="text-xs text-slate-500">
                  Volcano: {formatSourceMode(result.plume.volcano.source_mode)} · Weather:{' '}
                  {formatSourceMode(result.plume.weather_metadata.weather_source_mode)} · GIS: LOCAL DATASET · Pressure
                  level: {result.plume.plume_input.pressure_level_hpa} hPa · Timezone:{' '}
                  {result.plume.weather_metadata.timezone} · Base:{' '}
                  {result.plume.weather_metadata.forecast_base_timestamp}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 text-xs">
                {(['all', 1, 2, 3] as const).map((h) => (
                  <button
                    key={String(h)}
                    type="button"
                    onClick={() => setSelectedHorizon(h)}
                    className={`rounded-md border px-2.5 py-1 font-medium ${
                      selectedHorizon === h
                        ? 'border-[#0B1220] bg-[#0B1220] text-white'
                        : 'border-slate-300 bg-white text-slate-700'
                    }`}
                  >
                    {h === 'all' ? 'Semua Horizon' : `+${h}h`}
                  </button>
                ))}
              </div>
            </div>

            <div className="mb-3 flex flex-wrap gap-4 text-xs text-slate-700">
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
                    checked={layers[key]}
                    onChange={(e) => setLayers({ ...layers, [key]: e.target.checked })}
                  />
                  {label}
                </label>
              ))}
            </div>

            <PlumeImpactMap result={result} resultId={resultId} selectedHorizon={selectedHorizon} layers={layers} />
          </Card>

          <Card>
            <h3 className="text-base font-semibold text-slate-900">Hasil Proyeksi Plume</h3>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2 pr-3">Horizon</th>
                    <th className="py-2 pr-3">Timestamp</th>
                    <th className="py-2 pr-3">Jarak (m)</th>
                    <th className="py-2 pr-3">Bearing (°)</th>
                    <th className="py-2 pr-3">Koordinat Proyeksi (Lat, Lon)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.plume.projections
                    .filter((p) => selectedHorizon === 'all' || p.forecast_horizon_hours === selectedHorizon)
                    .map((p) => (
                      <tr key={p.forecast_horizon_hours}>
                        <td className="py-2 pr-3 font-medium">+{p.forecast_horizon_hours}h</td>
                        <td className="py-2 pr-3">{p.forecast_timestamp}</td>
                        <td className="py-2 pr-3">{p.distance_m.toFixed(1)}</td>
                        <td className="py-2 pr-3">{p.bearing_deg !== null ? p.bearing_deg.toFixed(1) : '—'}</td>
                        <td className="py-2 pr-3">
                          {p.projected_latitude.toFixed(4)}, {p.projected_longitude.toFixed(4)}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold text-slate-900">Analisis Dampak GIS</h3>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                Status: {result.gis_analysis.status}
              </span>
            </div>

            {result.gis_analysis.status === 'skipped_width_not_provided' && (
              <p className="mt-2 text-sm text-slate-600">
                Analisis GIS tidak dijalankan karena lebar koridor operasional belum diberikan.
              </p>
            )}

            {result.gis_analysis.status === 'skipped_stationary_plume' && (
              <p className="mt-2 text-sm text-slate-600">
                Analisis GIS tidak dijalankan karena plume tidak mengalami perpindahan (stationary).
              </p>
            )}

            {activeGisHorizon && (
              <div className="mt-4 space-y-4">
                <p className="text-xs text-slate-500">
                  Menampilkan hasil GIS untuk horizon <strong>+{activeGisHorizon.forecast_horizon_hours}h</strong> (
                  {activeGisHorizon.forecast_timestamp}).
                </p>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 text-slate-500">
                      <tr>
                        <th className="py-2 pr-3">Bandara</th>
                        <th className="py-2 pr-3">Kode</th>
                        <th className="py-2 pr-3">Status Irisan Koridor</th>
                        <th className="py-2 pr-3">Jarak ke Plume (km)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {activeGisHorizon.gis_result.airports.map((ap, idx) => (
                        <tr key={`${ap.ident ?? ap.name}-${idx}`}>
                          <td className="py-2 pr-3 font-medium">{ap.name}</td>
                          <td className="py-2 pr-3">{ap.iata_code || ap.ident || '—'}</td>
                          <td className="py-2 pr-3">
                            {ap.in_ash_polygon
                              ? 'Beririsan secara geometris dengan koridor proyeksi.'
                              : 'Tidak terdeteksi irisan geometris dengan koridor yang dianalisis.'}
                          </td>
                          <td className="py-2 pr-3">
                            {typeof ap.distance_to_plume_km === 'number'
                              ? ap.distance_to_plume_km.toFixed(2)
                              : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div>
                  <h4 className="mb-2 text-sm font-semibold text-slate-800">Wilayah Administratif (Kecamatan)</h4>
                  {activeGisHorizon.gis_result.dataset_sources?.districts === 'disabled' ? (
                    <p className="text-xs text-slate-500">Analisis kecamatan tidak dijalankan pada simulasi ini.</p>
                  ) : activeGisHorizon.gis_result.districts_summary.length === 0 ? (
                    <p className="text-xs text-slate-500">
                      Tidak ditemukan irisan geometris dengan kecamatan pada horizon ini.
                    </p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-slate-200 text-slate-500">
                          <tr>
                            <th className="py-2 pr-3">Kabupaten/Kota</th>
                            <th className="py-2 pr-3">Kecamatan</th>
                            <th className="py-2 pr-3">Luas Terdampak (km²)</th>
                            <th className="py-2 pr-3">Rasio (%)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {activeGisHorizon.gis_result.districts_summary.map((d, i) => (
                            <tr key={`${d.kab_kota}-${d.kecamatan}-${i}`}>
                              <td className="py-2 pr-3">{d.kab_kota}</td>
                              <td className="py-2 pr-3 font-medium">{d.kecamatan}</td>
                              <td className="py-2 pr-3">{d.luas_terdampak_km2.toFixed(2)}</td>
                              <td className="py-2 pr-3">{d.rasio_terdampak_pct.toFixed(2)}%</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              Visualisasi ini merupakan proyeksi lintasan plume berdasarkan prakiraan angin dan parameter tinggi kolom
              erupsi yang dimasukkan. Koridor merupakan representasi operasional lintasan dengan lebar yang ditentukan
              pengguna, bukan hasil pengukuran atau model dispersi abu vulkanik. Irisan geometri dengan bandara tidak
              secara otomatis menunjukkan kondisi keselamatan atau kebutuhan penutupan bandara.
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
