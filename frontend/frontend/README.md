# Frontend: Volcanic Ash Prediction System

React + Vite + TypeScript + Tailwind CSS v4 + React-Leaflet + Lucide.
Status: **prototipe dengan mock service** (semua nilai gunung, angin, PM10/PM2.5 adalah DEMO).

## Menjalankan
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
npm test           # uji aturan klasifikasi, pressure level, nesting poligon
npm run build
```

## Struktur
```
src/
  lib/        geo.ts (poligon tetesan, point-in-polygon), rules.ts (aturan proyek), analysis.ts
  services/   index.ts (kontrak layanan, titik sambung ke FastAPI)  ·  mock.ts (data demo)
  context/    AppContext.tsx (horizon, gunung terpilih, skenario, simulasi)
  components/ Layout, AshMap, panels, ui
  pages/      8 halaman sesuai dokumen
  data/       places.json (titik wilayah, PERKIRAAN) · airports.json (5 bandara dari data/raw)
public/data/  jatim-kabkota.geojson (batas kab/kota disederhanakan, 100 KB)
scripts/      prepare_data.py (membuat dua berkas data di atas dari data/raw/jatim.geojson)
```

## Menyambungkan backend / API live
Ganti isi fungsi di `src/services/index.ts` (tanda tangan tetap): `volcanoService`, `weatherService`
(Open-Meteo), `airQualityService`, `airportService`, `regionService`. Label header
(`DATA_SOURCE`) harus ikut diubah agar data mock tidak pernah tampil sebagai live.

## Keputusan yang diambil (lihat dokumen Bagian 6 & 9)
- A1/A2: kolom 2–5 km → 700 hPa. A3: level tertinggi dari semua kondisi. A4: PM10 berdiri sendiri.
- A5: di dalam +3 jam tanpa PM10 → UNKNOWN. A7: ETA dalam menit, angin 0 → "—".
- A8: belum ada buffer bandara.
- Batas kab/kota memakai data nyata repo; titik kecamatan masih perkiraan (belum GeoJSON kecamatan).
