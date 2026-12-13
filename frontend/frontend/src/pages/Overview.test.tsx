import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { ScenarioProvider, type ScenarioState } from '../context/ScenarioContext';
import type { PlumeImpactResponse } from '../services/plumeImpactService';

vi.mock('../components/PlumeImpactMap', () => ({
  default: ({ result, selectedHorizon }: { result: PlumeImpactResponse; selectedHorizon: number }) => (
    <div data-testid="plume-impact-map">
      PLUME_MAP:{result.plume.volcano.code}:H{selectedHorizon}:F{result.geometry.feature_collection.features.length}
    </div>
  ),
}));

vi.mock('../components/AshMap', () => ({
  default: ({ volcano }: { volcano?: { id: string; name: string } }) => (
    <div data-testid="ash-map-preview">VOLCANO_PREVIEW:{volcano?.id ?? 'NONE'}</div>
  ),
}));

vi.mock('../context/AppContext', () => ({
  useApp: () => ({
    status: 'ready',
    volcanoes: [
      { id: 'semeru', name: 'Semeru', region: 'Jawa Timur', lat: -8.108, lng: 112.92, history: [], report: null },
      { id: 'bromo', name: 'Bromo', region: 'Jawa Timur', lat: -7.942, lng: 112.95, history: [], report: null },
    ],
    airports: [],
    places: [],
    boundaries: null,
    selectedId: 'semeru',
    selectVolcano: vi.fn(),
    horizon: 3,
    setHorizon: vi.fn(),
    scenario: null,
    analysis: null,
    loadingScenario: false,
    lastUpdated: new Date('2026-12-13T12:00:00Z'),
    refresh: vi.fn(),
    simulation: null,
    runSimulation: vi.fn(),
    exitSimulation: vi.fn(),
  }),
}));

import Overview from './Overview';

function makeResult(
  volcanoMode: 'mock' | 'live' = 'mock',
  weatherMode: 'mock' | 'live' = 'mock',
  includeDistricts = true,
): PlumeImpactResponse {
  return {
    plume: {
      volcano: {
        code: 'SMR',
        name: 'Semeru',
        latitude: -8.108,
        longitude: 112.92,
        elevation_m: 3676,
        source_mode: volcanoMode,
      },
      plume_input: {
        eruption_column_height_m_agl: 4000,
        plume_altitude_m_asl: 7676,
        pressure_level_hpa: 500,
      },
      weather_metadata: {
        weather_source_mode: weatherMode,
        forecast_base_timestamp: '2026-12-13T12:00:00Z',
        timezone: 'UTC',
      },
      projections: [
        {
          forecast_horizon_hours: 3,
          forecast_timestamp: '2026-12-13T15:00:00Z',
          distance_m: 45200,
          bearing_deg: 85,
          total_east_m: 45000,
          total_north_m: 3900,
          projected_latitude: -8.07,
          projected_longitude: 113.33,
          intervals_used: [],
        },
      ],
      model_metadata: {
        method: 'piecewise_hourly_simple_advection',
        model_type: 'advection',
        coordinate_method: 'wgs84',
        assumptions: [],
        limitations: [],
      },
    },
    geometry: {
      volcano_code: 'SMR',
      corridor_generated: true,
      corridor_status: 'generated',
      corridor_half_width_m: 5000,
      corridor_width_m: 10000,
      stationary_horizons: [],
      feature_collection: {
        type: 'FeatureCollection',
        features: [
          {
            type: 'Feature',
            geometry: { type: 'Point', coordinates: [113.33, -8.07] },
            properties: {
              volcano_code: 'SMR',
              forecast_horizon_hours: 3,
              forecast_timestamp: '2026-12-13T15:00:00Z',
              geometry_semantics: 'projected_plume_position',
              model_method: 'piecewise_hourly_simple_advection',
              pressure_level_hpa: 500,
              is_observed_footprint: false,
              is_dispersion_footprint: false,
            },
          },
        ],
      },
    },
    gis_analysis: {
      status: 'completed',
      geometry_semantics: 'operational_trajectory_corridor',
      results: [
        {
          forecast_horizon_hours: 3,
          forecast_timestamp: '2026-12-13T15:00:00Z',
          gis_result: {
            source_coord_lon_lat: [112.92, -8.108],
            ash_geometry_type: 'Polygon',
            ash_polygon_geojson: {},
            airports: [
              {
                ident: 'WARA',
                iata_code: 'MLG',
                name: 'Abdul Rachman Saleh',
                in_ash_polygon: true,
                distance_to_source_km: 30.2,
              },
              {
                ident: 'WARR',
                iata_code: 'SUB',
                name: 'Juanda',
                in_ash_polygon: false,
                distance_to_source_km: 85.0,
              },
            ],
            districts_summary: includeDistricts
              ? [
                  {
                    kab_kota: 'Lumajang',
                    kecamatan: 'Candipuro',
                    jumlah_unit_poligon: 1,
                    luas_wilayah_km2: 120,
                    luas_terdampak_km2: 60,
                    rasio_terdampak_pct: 50.0,
                  },
                ]
              : [],
            districts_geojson: {},
            dataset_sources: {
              airports: 'bandara_jatim.json',
              districts: includeDistricts ? 'batas_kecamatan_jatim.geojson' : 'not_requested',
            },
          },
        },
      ],
    },
  };
}

function renderOverview(initialState?: Partial<ScenarioState>): string {
  return renderToStaticMarkup(
    <MemoryRouter>
      <ScenarioProvider initialState={initialState}>
        <Overview />
      </ScenarioProvider>
    </MemoryRouter>,
  );
}

describe('Overview Dashboard Shared Scenario Integration', () => {
  it('renders empty states when no activeVolcano is selected and shows VONA unavailable', () => {
    const html = renderOverview();
    expect(html).toContain('Belum dipilih');
    expect(html).toContain('Simulasi belum dijalankan');
    expect(html).toContain('VONA tidak tersedia');
    expect(html).toContain('DEMONSTRATION DATA');
    expect(html).not.toContain('ORANGE');
    expect(html).not.toContain('5 / 1');
  });

  it('renders Semeru preview map without fabricating trajectory when simulationResult is missing', () => {
    const html = renderOverview({
      activeVolcano: { code: 'SMR', name: 'Semeru', province: 'Jawa Timur', latitude: -8.108, longitude: 112.92 },
    });
    expect(html).toContain('Semeru (SMR)');
    expect(html).toContain('VOLCANO_PREVIEW:SMR');
    expect(html).toContain('Hasil proyeksi plume belum tersedia');
    expect(html).not.toContain('PLUME_MAP:');
  });

  it('renders Semeru simulationResult (mock source), GIS counts, and PlumeImpactMap', () => {
    const html = renderOverview({
      activeVolcano: { code: 'SMR', name: 'Semeru', province: 'Jawa Timur', elevation_m: 3676 },
      simulationInput: { eruptionColumnHeightM: 4000, corridorHalfWidthM: 5000, includeDistricts: true },
      simulationResult: makeResult('mock', 'mock', true),
      dataMode: 'api',
    });
    expect(html).toContain('API SIMULATION (MOCK SOURCE)');
    expect(html).toContain('4000 m AGL');
    expect(html).toContain('500 hPa');
    expect(html).toContain('1 / 2'); // airports
    expect(html).toContain('PLUME_MAP:SMR:H3:F1');
    expect(html).toContain('Klasifikasi risiko (HIGH / MEDIUM / LOW) belum tersedia dari backend');
    expect(html).not.toContain('ORANGE');
  });

  it('does not display Semeru simulationResult when activeVolcano is Bromo', () => {
    const html = renderOverview({
      activeVolcano: { code: 'BRO', name: 'Bromo', province: 'Jawa Timur', latitude: -7.942, longitude: 112.95 },
      simulationResult: makeResult('mock', 'mock', true),
      dataMode: 'api',
    });
    expect(html).toContain('Bromo (BRO)');
    expect(html).toContain('VOLCANO_PREVIEW:BRO');
    expect(html).not.toContain('PLUME_MAP:SMR');
    expect(html).toContain('Simulasi belum dijalankan');
  });

  it('shows Belum dianalisis when district analysis is disabled and LIVE badge when both sources are live', () => {
    const html = renderOverview({
      activeVolcano: { code: 'SMR', name: 'Semeru', province: 'Jawa Timur' },
      simulationInput: { eruptionColumnHeightM: 4000, corridorHalfWidthM: 5000, includeDistricts: false },
      simulationResult: makeResult('live', 'live', false),
      dataMode: 'api',
    });
    expect(html).toContain('LIVE SIMULATION');
    expect(html).toContain('Belum dianalisis');
    expect(html).toContain('Analisis kecamatan tidak diaktifkan');
  });
});
