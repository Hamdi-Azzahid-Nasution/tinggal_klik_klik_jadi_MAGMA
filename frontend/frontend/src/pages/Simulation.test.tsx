import { describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { ScenarioProvider } from '../context/ScenarioContext';

vi.mock('../components/PlumeImpactMap', () => ({ default: () => null }));

import Simulation, { VolcanoSelectField } from './Simulation';

describe('Simulation volcano dropdown states', () => {
  it('renders loading state initially with disabled Jalankan Proyeksi button', () => {
    const html = renderToStaticMarkup(
      <ScenarioProvider>
        <Simulation />
      </ScenarioProvider>,
    );
    expect(html).toContain('Memuat daftar gunung berapi...');
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Jalankan Proyeksi<\/button>/);
  });

  it('renders empty state message when no East Java volcanoes exist', () => {
    const html = renderToStaticMarkup(
      <VolcanoSelectField
        volcanoes={[]}
        volcanoCode=""
        volcanoLoading={false}
        volcanoError={null}
        onChange={vi.fn()}
        onRetry={vi.fn()}
      />,
    );
    expect(html).toContain('Tidak ada data gunung berapi Jawa Timur');
    expect(html).not.toContain('Coba Lagi');
  });

  it('renders error state and Coba Lagi button that triggers retry', () => {
    const onRetry = vi.fn();
    const element = VolcanoSelectField({
      volcanoes: [],
      volcanoCode: '',
      volcanoLoading: false,
      volcanoError: 'Layanan eksternal gagal merespons (HTTP 403).',
      onChange: vi.fn(),
      onRetry,
    });
    const html = renderToStaticMarkup(element);
    expect(html).toContain('Gagal memuat daftar gunung berapi');
    expect(html).toContain('Layanan eksternal gagal merespons (HTTP 403).');
    expect(html).toContain('Coba Lagi');

    // Verify retry handler is wired to the Coba Lagi button
    const children = element.props.children as unknown[];
    const errorBox = children[2] as { props: { children: unknown[] } };
    const retryBtn = errorBox.props.children[1] as { props: { onClick: () => void } };
    retryBtn.props.onClick();
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('renders backend volcano options when loaded', () => {
    const html = renderToStaticMarkup(
      <VolcanoSelectField
        volcanoes={[{ code: 'SMR', name: 'Semeru', province: 'Jawa Timur' }]}
        volcanoCode="SMR"
        volcanoLoading={false}
        volcanoError={null}
        onChange={vi.fn()}
        onRetry={vi.fn()}
      />,
    );
    expect(html).toContain('Semeru (SMR)');
    expect(html).not.toContain('Memuat daftar gunung berapi...');
  });
});
