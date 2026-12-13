import { describe, expect, it, vi, afterEach } from 'vitest';
import {
  fetchBackendVolcanoes,
  fetchBackendVolcanoesWithMeta,
  PlumeImpactApiError,
  runPlumeAshImpact,
} from './plumeImpactService';

describe('plumeImpactService', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('sends POST /api/plume/ash-impact without corridor_half_width_m when omitted', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        plume: { volcano: { code: 'SMR' }, projections: [] },
        geometry: { corridor_generated: false, feature_collection: { type: 'FeatureCollection', features: [] } },
        gis_analysis: { status: 'skipped_width_not_provided', geometry_semantics: 'operational_trajectory_corridor', results: [] },
      }),
    });
    vi.stubGlobal('fetch', fetchMock);

    const res = await runPlumeAshImpact({
      volcano_code: 'SMR',
      eruption_column_height_m_agl: 3000,
      include_districts: false,
    });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain('/api/plume/ash-impact');
    expect(init.method).toBe('POST');
    const body = JSON.parse(init.body as string);
    expect(body).not.toHaveProperty('corridor_half_width_m');
    expect(body.include_districts).toBe(false);
    expect(res.gis_analysis.status).toBe('skipped_width_not_provided');
  });

  it('includes corridor_half_width_m and include_districts when provided', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        plume: { volcano: { code: 'SMR' }, projections: [] },
        geometry: { corridor_generated: true, feature_collection: { type: 'FeatureCollection', features: [] } },
        gis_analysis: { status: 'completed', geometry_semantics: 'operational_trajectory_corridor', results: [] },
      }),
    });
    vi.stubGlobal('fetch', fetchMock);

    await runPlumeAshImpact({
      volcano_code: 'SMR',
      eruption_column_height_m_agl: 3000,
      corridor_half_width_m: 5000,
      include_districts: true,
    });

    const body = JSON.parse((fetchMock.mock.calls[0][1] as RequestInit).body as string);
    expect(body.corridor_half_width_m).toBe(5000);
    expect(body.include_districts).toBe(true);
  });

  it('throws PlumeImpactApiError on HTTP error without falling back to mock', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => ({ detail: 'Invalid horizon' }),
      }),
    );

    await expect(
      runPlumeAshImpact({
        volcano_code: 'SMR',
        eruption_column_height_m_agl: 3000,
        include_districts: false,
      }),
    ).rejects.toThrow(PlumeImpactApiError);
  });

  it('fetches backend volcanoes from /api/volcanoes filtered to Jawa Timur without mock fallback', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          items: [
            { ga_code: 'SMR', ga_nama_gapi: 'Semeru', ga_prov_gapi: 'Jawa Timur' },
            { ga_code: 'AGU', ga_nama_gapi: 'Agung', ga_prov_gapi: 'Bali' },
            { ga_code: 'MER', ga_nama_gapi: 'Merapi', ga_prov_gapi: 'Jawa Tengah' },
          ],
        }),
      }),
    );
    const list = await fetchBackendVolcanoes();
    expect(list).toEqual([{ code: 'SMR', name: 'Semeru', province: 'Jawa Timur' }]);

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ items: [{ ga_code: 'AGU', ga_nama_gapi: 'Agung', ga_prov_gapi: 'Bali' }] }),
      }),
    );
    const emptyList = await fetchBackendVolcanoes();
    expect(emptyList).toEqual([]);

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 502,
        json: async () => ({ detail: 'MAGMA authentication failed (HTTP 403)' }),
      }),
    );
    await expect(fetchBackendVolcanoes()).rejects.toThrow(
      'Layanan eksternal gagal merespons (MAGMA authentication failed (HTTP 403)).',
    );

    vi.stubGlobal(
      'fetch',
      vi.fn().mockRejectedValue(Object.assign(new Error('Aborted'), { name: 'AbortError' })),
    );
    await expect(fetchBackendVolcanoes()).rejects.toThrow(
      'Timeout saat memuat daftar gunung berapi dari backend.',
    );
  });

  it('parses offline snapshot metadata from /api/volcanoes', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          source_mode: 'snapshot',
          source: 'magma_snapshot',
          original_source: 'magma_open_api_v2',
          fetched_at: '2026-12-13T12:19:53.118920Z',
          served_at: '2026-12-13T14:00:00Z',
          is_stale: true,
          count: 69,
          items: [
            { ga_code: 'SMR', ga_nama_gapi: 'Semeru', ga_prov_gapi: 'Jawa Timur' },
            { ga_code: 'AGU', ga_nama_gapi: 'Agung', ga_prov_gapi: 'Bali' },
          ],
        }),
      }),
    );

    const metaRes = await fetchBackendVolcanoesWithMeta();
    expect(metaRes.sourceMode).toBe('snapshot');
    expect(metaRes.originalSource).toBe('magma_open_api_v2');
    expect(metaRes.fetchedAt).toBe('2026-12-13T12:19:53.118920Z');
    expect(metaRes.isStale).toBe(true);
    expect(metaRes.totalCount).toBe(69);
    expect(metaRes.items).toEqual([{ code: 'SMR', name: 'Semeru', province: 'Jawa Timur' }]);
  });
});
