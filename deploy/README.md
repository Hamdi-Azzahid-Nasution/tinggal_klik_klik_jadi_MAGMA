# MAGMA Production Deployment Guide (Ubuntu 24.04 LTS VPS)

Arsitektur container pada satu VPS menggunakan Docker Compose (`name: magma`):
- **`magma-web`**: Nginx (`1.27-alpine`) menyajikan static React/Vite SPA di port `80` dan bertindak sebagai reverse proxy `/api/` menuju backend internal.
- **`magma-backend`**: FastAPI + Uvicorn (1 worker) + GIS Engine (`geopandas`, `shapely`, `pyproj`) + Plume Engine + Offline Snapshot pada network internal `magma-internal` (port `8000` tidak diekspos ke publik).

## 1. Persiapan Environment di VPS

```bash
cp deploy/backend.env.example deploy/backend.env
nano deploy/backend.env
```

- Default aman untuk demo offline: `MAGMA_MODE=snapshot`, `WEATHER_MODE=mock`, `AIR_QUALITY_MODE=mock`.
- Jika ingin menyertakan CARTO basemap API key saat build frontend, ekspor di shell sebelum build:
  ```bash
  export VITE_CARTO_API_KEY="your_carto_key"
  ```
  *(Kosongkan jika belum tersedia; basemap tetap termuat dengan pemberitahuan konfigurasi.)*

## 2. Build & Jalankan dengan Docker Compose

```bash
docker compose build
docker compose up -d
```

## 3. Verifikasi Kesehatan Service

```bash
docker compose ps
curl -i http://127.0.0.1/api/health
curl -i http://127.0.0.1/api/openapi.json
curl -i http://127.0.0.1/simulation
```

## 4. Catatan RAM & GIS (`3.8 GB RAM + 2 GB Swap`)

- `data/raw/batas_kecamatan_jatim.geojson` berukuran **~92.9 MB**. Ketika `include_districts=true` dipanggil, GeoPandas membaca seluruh GeoJSON ke memori, melakukan reprojection ke `EPSG:32749`, lalu menjalankan `overlay(..., how="intersection")` untuk hingga 3 horizon. Proses ini dapat memakan **~600 MB–1.2 GB RAM** sementara.
- Oleh karena itu:
  - `magma-backend` dijalankan dengan **`--workers 1`** untuk mencegah duplikasi memori antar-worker.
  - Tidak ada hard memory limit yang terlalu rendah pada container backend agar proses GIS kecamatan tidak terkena `OOMKilled`.
  - Tidak ada service tambahan (database/Redis/Celery) yang tidak diperlukan.
