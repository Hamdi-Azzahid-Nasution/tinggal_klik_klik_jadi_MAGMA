import { describe, expect, it } from 'vitest';
import { getCartoBasemapConfig } from './basemap';

describe('getCartoBasemapConfig', () => {
  it('returns notice and base URL without key when VITE_CARTO_API_KEY is empty', () => {
    const cfg = getCartoBasemapConfig('');
    expect(cfg.hasCartoApiKey).toBe(false);
    expect(cfg.url).toBe('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png');
    expect(cfg.attribution).toContain('OpenStreetMap contributors');
    expect(cfg.attribution).toContain('CARTO');
    expect(cfg.configNotice).toContain('VITE_CARTO_API_KEY');
  });

  it('appends encoded key query parameter when VITE_CARTO_API_KEY is provided', () => {
    const cfg = getCartoBasemapConfig('test key+123');
    expect(cfg.hasCartoApiKey).toBe(true);
    expect(cfg.url).toBe('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png?key=test%20key%2B123');
    expect(cfg.configNotice).toBeNull();
    expect(cfg.attribution).toContain('OpenStreetMap contributors');
    expect(cfg.attribution).toContain('CARTO');
  });
});
