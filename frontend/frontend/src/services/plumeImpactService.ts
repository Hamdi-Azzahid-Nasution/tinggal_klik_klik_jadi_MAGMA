const rawApiBase = (import.meta.env?.VITE_API_BASE_URL as string | undefined)?.trim().replace(/\/+$/, '');
export const API_BASE_URL: string =
  rawApiBase === undefined
    ? 'http://127.0.0.1:8000'
    : rawApiBase === '/api'
      ? ''
      : rawApiBase || 'http://127.0.0.1:8000';

export interface PlumeImpactRequest {
  volcano_code: string;
  eruption_column_height_m_agl: number;
  forecast_base_timestamp?: string;
  forecast_horizons_hours?: (1 | 2 | 3)[];
  corridor_half_width_m?: number;
  include_districts: boolean;
}

export interface PlumeVolcanoInfo {
  code: string;
  name: string;
  latitude: number;
  longitude: number;
  elevation_m: number;
  source_mode: string;
}

export interface PlumeInputSummary {
  eruption_column_height_m_agl: number;
  plume_altitude_m_asl: number;
  pressure_level_hpa: 850 | 700 | 500;
}

export interface PlumeWeatherMetadata {
  weather_source_mode: 'mock' | 'live';
  forecast_base_timestamp: string;
  timezone: string;
}

export interface PlumeIntervalDetail {
  start_timestamp: string;
  end_timestamp: string;
  duration_seconds: number;
  pressure_level_hpa: 850 | 700 | 500;
  wind_speed_ms: number;
  wind_direction_deg: number;
  bearing_deg: number;
  geopotential_height_m: number | null;
  delta_east_m: number;
  delta_north_m: number;
}

export interface PlumeHorizonProjection {
  forecast_horizon_hours: number;
  forecast_timestamp: string;
  distance_m: number;
  bearing_deg: number | null;
  total_east_m: number;
  total_north_m: number;
  projected_latitude: number;
  projected_longitude: number;
  intervals_used: PlumeIntervalDetail[];
}

export interface PlumeModelMetadata {
  method: string;
  model_type: string;
  coordinate_method: string;
  assumptions: string[];
  limitations: string[];
}

export interface PlumeProjectResponse {
  volcano: PlumeVolcanoInfo;
  plume_input: PlumeInputSummary;
  weather_metadata: PlumeWeatherMetadata;
  projections: PlumeHorizonProjection[];
  model_metadata: PlumeModelMetadata;
}

export type PlumeGeoJSONGeometry =
  | { type: 'Point'; coordinates: [number, number] }
  | { type: 'LineString'; coordinates: [number, number][] }
  | { type: 'Polygon'; coordinates: [number, number][][] }
  | { type: 'MultiPolygon'; coordinates: [number, number][][][] };

export interface PlumeGeoJSONFeature {
  type: 'Feature';
  geometry: PlumeGeoJSONGeometry;
  properties: {
    volcano_code: string;
    forecast_horizon_hours: number;
    forecast_timestamp: string;
    geometry_semantics:
      | 'projected_plume_position'
      | 'plume_trajectory'
      | 'operational_trajectory_corridor';
    model_method: string;
    pressure_level_hpa: number;
    is_observed_footprint: boolean;
    is_dispersion_footprint: boolean;
    corridor_half_width_m?: number;
    corridor_width_m?: number;
    width_source?: string;
  };
}

export interface PlumeFeatureCollection {
  type: 'FeatureCollection';
  features: PlumeGeoJSONFeature[];
}

export interface PlumeGeometryResult {
  volcano_code: string;
  corridor_generated: boolean;
  corridor_status: string;
  corridor_half_width_m: number | null;
  corridor_width_m: number | null;
  stationary_horizons: number[];
  feature_collection: PlumeFeatureCollection;
}

export interface GISAirportRecord {
  ident?: string;
  iata_code?: string | null;
  name: string;
  municipality?: string | null;
  latitude?: number;
  longitude?: number;
  in_ash_polygon: boolean;
  distance_to_plume_km?: number;
  distance_to_source_km?: number;
  NAME_1?: string | null;
  NAME_2?: string | null;
}

export interface GISDistrictSummaryRecord {
  kab_kota: string;
  kecamatan: string;
  jumlah_unit_poligon: number;
  luas_wilayah_km2: number;
  luas_terdampak_km2: number;
  rasio_terdampak_pct: number;
}

export interface AshImpactResult {
  source_coord_lon_lat: number[];
  ash_geometry_type: string;
  ash_polygon_geojson: Record<string, unknown>;
  airports: GISAirportRecord[];
  districts_summary: GISDistrictSummaryRecord[];
  districts_geojson: Record<string, unknown>;
  dataset_sources: Record<string, string>;
}

export interface PlumeHorizonGISResult {
  forecast_horizon_hours: number;
  forecast_timestamp: string;
  gis_result: AshImpactResult;
}

export interface PlumeGISAnalysisSummary {
  status: 'completed' | 'skipped_width_not_provided' | 'skipped_stationary_plume';
  geometry_semantics: string;
  results: PlumeHorizonGISResult[];
}

export interface PlumeImpactResponse {
  plume: PlumeProjectResponse;
  geometry: PlumeGeometryResult;
  gis_analysis: PlumeGISAnalysisSummary;
}

export class PlumeImpactApiError extends Error {
  statusCode: number | null;
  constructor(message: string, statusCode: number | null = null) {
    super(message);
    this.name = 'PlumeImpactApiError';
    this.statusCode = statusCode;
  }
}

function formatHttpError(status: number, detail?: string): string {
  const suffix = detail ? ` (${detail})` : '';
  switch (status) {
    case 404:
      return `Gunung berapi tidak ditemukan${suffix}.`;
    case 422:
      return `Input tidak valid${suffix}.`;
    case 429:
      return `Request terkena rate limit dari layanan eksternal${suffix}.`;
    case 500:
      return `Kesalahan internal pemrosesan geometri atau GIS${suffix}.`;
    case 502:
      return `Layanan eksternal gagal merespons${suffix}.`;
    case 503:
      return `Data atau layanan sementara tidak tersedia${suffix}.`;
    case 504:
      return `Timeout saat menghubungi layanan eksternal${suffix}.`;
    default:
      return `Gagal memproses permintaan (HTTP ${status})${suffix}.`;
  }
}

async function extractErrorDetail(response: Response): Promise<string | undefined> {
  try {
    const errJson = (await response.json()) as { detail?: unknown };
    if (typeof errJson.detail === 'string' && errJson.detail.trim()) {
      return errJson.detail;
    }
  } catch {
    // ignore non-JSON error body
  }
  return undefined;
}

export async function runPlumeAshImpact(req: PlumeImpactRequest): Promise<PlumeImpactResponse> {
  const payload: Record<string, unknown> = {
    volcano_code: req.volcano_code,
    eruption_column_height_m_agl: req.eruption_column_height_m_agl,
    forecast_horizons_hours: req.forecast_horizons_hours ?? [1, 2, 3],
    include_districts: req.include_districts,
  };
  if (req.forecast_base_timestamp) {
    payload.forecast_base_timestamp = req.forecast_base_timestamp;
  }
  if (req.corridor_half_width_m !== undefined) {
    payload.corridor_half_width_m = req.corridor_half_width_m;
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/plume/ash-impact`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  } catch {
    throw new PlumeImpactApiError(
      `Tidak dapat terhubung ke backend (${API_BASE_URL}). Pastikan server FastAPI berjalan.`,
      null,
    );
  }

  if (!response.ok) {
    const detail = await extractErrorDetail(response);
    throw new PlumeImpactApiError(formatHttpError(response.status, detail), response.status);
  }

  return (await response.json()) as PlumeImpactResponse;
}

export interface BackendVolcanoOption {
  code: string;
  name: string;
  province: string | null;
}

export interface BackendVolcanoesResult {
  sourceMode: string | null;
  source: string | null;
  originalSource: string | null;
  fetchedAt: string | null;
  servedAt: string | null;
  isStale: boolean;
  totalCount: number;
  items: BackendVolcanoOption[];
}

export const VOLCANO_FETCH_TIMEOUT_MS = 15000;

export async function fetchBackendVolcanoesWithMeta(): Promise<BackendVolcanoesResult> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), VOLCANO_FETCH_TIMEOUT_MS);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/volcanoes`, { signal: controller.signal });
  } catch (err) {
    if (err instanceof Error && err.name === 'AbortError') {
      throw new PlumeImpactApiError(
        'Timeout saat memuat daftar gunung berapi dari backend.',
        null,
      );
    }
    throw new PlumeImpactApiError(
      `Tidak dapat terhubung ke backend (${API_BASE_URL}) untuk memuat daftar gunung berapi.`,
      null,
    );
  } finally {
    clearTimeout(timeoutId);
  }

  if (!response.ok) {
    const detail = await extractErrorDetail(response);
    throw new PlumeImpactApiError(formatHttpError(response.status, detail), response.status);
  }
  const data = (await response.json()) as {
    source_mode?: string;
    source?: string;
    original_source?: string | null;
    fetched_at?: string;
    served_at?: string | null;
    is_stale?: boolean;
    count?: number;
    items?: { ga_code: string; ga_nama_gapi: string; ga_prov_gapi?: string | null }[];
  };
  if (!Array.isArray(data.items)) {
    throw new PlumeImpactApiError('Format daftar gunung berapi dari backend tidak valid.', response.status);
  }
  return {
    sourceMode: typeof data.source_mode === 'string' ? data.source_mode : null,
    source: typeof data.source === 'string' ? data.source : null,
    originalSource: typeof data.original_source === 'string' ? data.original_source : null,
    fetchedAt: typeof data.fetched_at === 'string' ? data.fetched_at : null,
    servedAt: typeof data.served_at === 'string' ? data.served_at : null,
    isStale: Boolean(data.is_stale),
    totalCount: typeof data.count === 'number' ? data.count : data.items.length,
    items: data.items
      .filter((item) => (item.ga_prov_gapi ?? '').toLowerCase().includes('jawa timur'))
      .map((item) => ({
        code: item.ga_code,
        name: item.ga_nama_gapi,
        province: item.ga_prov_gapi ?? null,
      })),
  };
}

export async function fetchBackendVolcanoes(): Promise<BackendVolcanoOption[]> {
  const res = await fetchBackendVolcanoesWithMeta();
  return res.items;
}
