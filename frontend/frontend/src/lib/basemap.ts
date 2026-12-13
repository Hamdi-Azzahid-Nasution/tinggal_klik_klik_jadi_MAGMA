export interface CartoBasemapConfig {
  url: string;
  attribution: string;
  hasCartoApiKey: boolean;
  configNotice: string | null;
}

const CARTO_LIGHT_ALL_BASE_URL = 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png';
const CARTO_ATTRIBUTION = '&copy; OpenStreetMap contributors &copy; CARTO';

export function getCartoBasemapConfig(apiKeyOverride?: string): CartoBasemapConfig {
  const rawKey =
    apiKeyOverride !== undefined
      ? apiKeyOverride
      : ((import.meta.env?.VITE_CARTO_API_KEY as string | undefined) ?? '');
  const apiKey = rawKey.trim();

  if (!apiKey) {
    return {
      url: CARTO_LIGHT_ALL_BASE_URL,
      attribution: CARTO_ATTRIBUTION,
      hasCartoApiKey: false,
      configNotice:
        'VITE_CARTO_API_KEY belum dikonfigurasi pada environment frontend lokal. Basemap CARTO dapat menampilkan watermark API key hingga key valid ditambahkan.',
    };
  }

  return {
    url: `${CARTO_LIGHT_ALL_BASE_URL}?key=${encodeURIComponent(apiKey)}`,
    attribution: CARTO_ATTRIBUTION,
    hasCartoApiKey: true,
    configNotice: null,
  };
}
