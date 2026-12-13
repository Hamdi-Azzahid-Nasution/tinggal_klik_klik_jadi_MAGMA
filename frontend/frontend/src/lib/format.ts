export const fmtWIB = (iso: string | null | undefined) =>
  iso ? new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Jakarta' }).format(new Date(iso)) + ' WIB' : '—';
export const fmtDateWIB = (iso: string) =>
  new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'Asia/Jakarta' }).format(new Date(iso));
export const fmtEta = (min: number | null) => {
  if (min === null || !isFinite(min)) return '—';
  const m = Math.round(min);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')} min`;
};
export const fmtKm = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${v.toFixed(1)} km`);
export const fmtUg = (v: number | null) => (v === null ? '—' : `${v} µg/m³`);
