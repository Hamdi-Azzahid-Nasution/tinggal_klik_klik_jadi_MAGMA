# Brainstorming Pengembangan Backend

## Volcanic Ash Prediction System --- MAGMA

> **Tujuan dokumen:** menjadi brief teknis untuk Antigravity agar dapat
> membaca repository, memahami kondisi saat ini, mengidentifikasi
> kekurangan backend, lalu mengusulkan dan mengimplementasikan integrasi
> backend secara bertahap.
>
> **Acuan utama:** source code repository `tinggal_klik_klik_jadi_MAGMA`
> dan dokumen rancangan `Rancangan Awal V.1.3`.
>
> **Prinsip penting:** jangan membangun ulang bagian yang sudah
> tersedia. Audit kode aktual terlebih dahulu, pertahankan frontend yang
> sudah berjalan, dan manfaatkan modul GIS yang sudah ada.

------------------------------------------------------------------------

# 1. Gambaran Umum Proyek

Aplikasi ini bertujuan memantau aktivitas gunung api dan memperkirakan
sebaran abu vulkanik di Jawa Timur untuk horizon +1, +2, dan +3 jam.

Sistem menggabungkan:

1.  **MAGMA Indonesia** --- informasi gunung api, laporan erupsi, tinggi
    kolom abu, dan VONA.
2.  **Open-Meteo Weather API** --- arah dan kecepatan angin pada
    pressure level yang relevan.
3.  **Open-Meteo Air Quality API** --- data PM10 dan PM2.5.
4.  **Data spasial** --- batas kecamatan dan data bandara Jawa Timur.
5.  **Plume Engine** --- pembentukan poligon estimasi sebaran abu.
6.  **GIS / Spatial Engine** --- intersection poligon dengan wilayah
    kecamatan dan titik bandara.
7.  **Frontend React** --- dashboard, peta, laporan dampak, monitoring
    bandara, cek lokasi, dan simulasi.

Hasil sistem adalah **estimasi berbasis model dan data publik**, bukan
peringatan resmi dan bukan pengganti informasi PVMBG/BMKG.

# 2. Temuan Audit Repository Saat Ini

## 2.1 Frontend

Frontend berada di:

`frontend/frontend/`

Teknologi yang terlihat dari repository: - React - TypeScript - Vite -
Leaflet - Tailwind CSS

Halaman yang sudah tersedia: - `src/pages/Overview.tsx` -
`src/pages/Volcanoes.tsx` - `src/pages/MapPage.tsx` -
`src/pages/Impact.tsx` - `src/pages/Aviation.tsx` -
`src/pages/Location.tsx` - `src/pages/Simulation.tsx` -
`src/pages/Sources.tsx`

Komponen dan state: - `src/components/AshMap.tsx` -
`src/components/panels.tsx` - `src/context/AppContext.tsx`

## 2.2 Frontend masih menggunakan mock service

File utama:

`frontend/frontend/src/services/index.ts`

Temuan: - `DATA_SOURCE.mode` masih bernilai `demo`. -
`volcanoService.list()` mengambil `MOCK_VOLCANOES`. -
`airportService.list()` mengambil `MOCK_AIRPORTS`. -
`weatherService.getWind()` mengambil `mockWind`. -
`airQualityService.get` menggunakan `mockAirQuality`. -
`regionService.places()` mengambil `MOCK_PLACES`. - Batas kabupaten/kota
dibaca dari file statis frontend. - Belum terlihat request ke backend
FastAPI.

Mock data berada di:

`frontend/frontend/src/services/mock.ts`

**Implikasi:** UI sudah tersedia, tetapi sebagian besar data operasional
masih berasal dari mock. Jangan menghapus mock service; pertahankan
sebagai mode demo/fallback yang eksplisit.

## 2.3 Perhitungan plume dan dampak masih ada di frontend

File: - `frontend/frontend/src/lib/analysis.ts` -
`frontend/frontend/src/lib/rules.ts` -
`frontend/frontend/src/lib/geo.ts`

Temuan: - `analysis.ts` membentuk poligon +1, +2, +3 jam. - File
tersebut menghitung wilayah terdampak dan dampak bandara. - `rules.ts`
berisi pemilihan pressure level, pembalikan arah angin, panjang plume,
ETA, klasifikasi, dan rekomendasi mitigasi. - Fungsi simulasi frontend
melakukan validasi parameter, tetapi belum mengirim simulasi ke endpoint
backend.

**Implikasi:** logika inti masih berjalan di browser. Untuk arsitektur
yang direncanakan, backend harus menjadi sumber hasil analisis utama.
Frontend berfokus pada input, visualisasi, dan interaksi pengguna.

## 2.4 Modul GIS Python sudah tersedia

File utama:

`script/analisis_dampak_bandara.py`

Fungsi yang ditemukan: - `validate_and_prepare_ash_input()` -
`load_district_boundaries()` - `detect_affected_districts()` -
`summarize_affected_districts()` - `load_airports()` -
`load_boundaries()` - `analyze_ash_plume_impact()` - `attach_region()` -
`save_impact_results()` - `save_interactive_map()` -
`run_ash_impact_analysis()`

Fungsi integrasi utama yang sudah didokumentasikan:

``` python
from script.analisis_dampak_bandara import run_ash_impact_analysis

result = run_ash_impact_analysis(
    ash_polygon_geojson=plume_geojson,
    source_coord_lon_lat=[112.922, -8.108],
)
```

Modul ini menerima geometri GeoJSON `Polygon` atau `MultiPolygon` dalam
CRS EPSG:4326 dengan urutan koordinat `[longitude, latitude]`.

Output penting: - `result["ash_polygon_geojson"]` -
`result["airports"]["records"]` -
`result["districts"]["summary_records"]` -
`result["districts"]["raw_gdf"]`

**Implikasi:** jangan membuat ulang GIS engine tanpa alasan. Pelajari
dan integrasikan fungsi ini ke backend API.

## 2.5 Data dan output GIS

Data yang tersedia di repository: - `data/raw/bandara_jatim.json` -
`data/raw/jatim.geojson` - `frontend/frontend/src/data/airports.json` -
`frontend/frontend/src/data/places.json` -
`frontend/frontend/public/data/jatim-kabkota.geojson`

Output hasil analisis statis yang juga tersedia: -
`output/dampak_bandara.json` - `output/dampak_bandara.geojson` -
`output/kecamatan_terdampak.json` -
`output/kecamatan_terdampak.geojson` - `output/peta_dampak_bandara.html`

Catatan penting: - File `data/raw/batas_kecamatan_jatim.geojson` tidak
disertakan di Git repository karena ukurannya sekitar 90 MB. -
`script/ambil_data_kec.py` disediakan untuk mengunduh/menggabungkan data
batas kecamatan. - `handoff_be_fe.txt` menjelaskan bahwa file tersebut
harus tersedia pada mesin yang menjalankan analisis kecamatan. - Output
di folder `output/` adalah hasil ekspor/hasil analisis yang sudah ada,
**bukan bukti bahwa API backend live telah tersedia**.

## 2.6 Dokumen handoff GIS

Baca juga:

`handoff_be_fe.txt`

Dokumen tersebut sudah menjelaskan: - pembagian tugas BE, GIS, dan FE; -
fungsi GIS yang harus dipanggil backend; - format input GeoJSON; -
format output bandara dan kecamatan; - kebutuhan file batas kecamatan.

Jadikan file ini sebagai kontrak integrasi GIS yang harus dipertahankan,
kecuali ada alasan teknis yang didokumentasikan.

## 2.7 Status backend berdasarkan repository

Pada struktur ZIP yang diperiksa belum ditemukan aplikasi FastAPI,
router API, Pydantic schemas, konfigurasi CORS, dependency backend, atau
konfigurasi deployment backend.

Kesimpulan audit: - Frontend: tersedia. - Mock service: tersedia. -
Logika plume/rules di frontend: tersedia. - Modul GIS Python:
tersedia. - Output GIS statis: tersedia. - Backend FastAPI terintegrasi:
belum ditemukan. - Integrasi live MAGMA: belum ditemukan. - Integrasi
live Open-Meteo Weather: belum ditemukan. - Integrasi live Open-Meteo
Air Quality: belum ditemukan. - Integrasi frontend ke REST API: belum
ditemukan.

------------------------------------------------------------------------

# 3. Target Arsitektur yang Diinginkan

Backend menjadi pusat orkestrasi. Frontend tidak lagi mengambil
keputusan analisis utama dari mock atau menghitung ulang plume sendiri
pada mode live.

``` text
┌──────────────────────────────────────────────┐
│             FRONTEND: REACT + VITE            │
│ Dashboard | Map | Impact | Aviation | Simulasi│
└──────────────────────┬───────────────────────┘
                       │ HTTP REST / JSON
                       ▼
┌──────────────────────────────────────────────┐
│                BACKEND: FASTAPI               │
│                                              │
│ API Routers                                  │
│ Validation / Pydantic Schemas                │
│ Orchestration Service                       │
│ Cache + Error Handling                       │
└───────────────┬──────────────────────────────┘
                │
       ┌────────┼───────────┐
       ▼        ▼           ▼
   MAGMA API  Open-Meteo  Open-Meteo
   Volcano/   Weather     Air Quality
   Eruption
       │        │           │
       └────────┼───────────┘
                ▼
┌──────────────────────────────────────────────┐
│              DOMAIN / ANALYSIS ENGINE        │
│                                              │
│ Plume Engine                                 │
│ Pressure-Level Selector                      │
│ Spatial Engine (existing GIS module)         │
│ Impact Classification Engine                │
│ ETA / Airport Risk Processing                │
└──────────────────────┬───────────────────────┘
                       ▼
┌──────────────────────────────────────────────┐
│ DATA FILES + IN-MEMORY CACHE                 │
│ Kecamatan GeoJSON | Bandara JSON | Boundaries│
└──────────────────────────────────────────────┘
```

Untuk MVP sesuai dokumen rancangan, gunakan: - Python + FastAPI. -
GeoPandas + Shapely + NumPy. - GeoJSON statis yang dimuat saat startup
bila memungkinkan. - In-memory cache sekitar 5--10 menit untuk data API
eksternal. - PostgreSQL/PostGIS bukan kebutuhan MVP; dalam dokumen hanya
dicatat sebagai pengembangan setelah MVP.

# 4. Brainstorming Komponen Backend yang Kurang

## 4.1 FastAPI Application Foundation

**Status: belum ditemukan di repository.**

Hal yang perlu ditambahkan: - `backend/main.py` sebagai entry point
FastAPI. - Registrasi router. - CORS agar frontend Vite dapat mengakses
backend. - Pydantic request/response schemas. - Konfigurasi
environment. - Logging. - Global exception handler. - Health check. -
Swagger/OpenAPI otomatis dari FastAPI. - Dependency dan
`requirements.txt` atau `pyproject.toml`.

Pertanyaan desain: - Apakah seluruh router menggunakan prefix `/api`? -
Bagaimana format standar error response? - Bagaimana membedakan error
API eksternal, error validasi, dan error GIS? - Bagaimana backend
melaporkan status sumber data kepada frontend?

Usulan struktur awal:

``` text
backend/
├── main.py
├── requirements.txt
├── .env.example
├── config.py
├── api/
│   ├── health.py
│   ├── volcanoes.py
│   ├── weather.py
│   ├── air_quality.py
│   ├── dispersion.py
│   ├── impact.py
│   ├── airports.py
│   └── simulation.py
├── schemas/
│   ├── common.py
│   ├── volcano.py
│   ├── weather.py
│   ├── dispersion.py
│   ├── impact.py
│   └── simulation.py
├── services/
│   ├── magma_service.py
│   ├── weather_service.py
│   ├── air_quality_service.py
│   ├── cache_service.py
│   └── dispersion_service.py
├── engine/
│   ├── plume_engine.py
│   ├── spatial_engine.py
│   ├── classification_engine.py
│   └── pressure_level.py
├── data/
│   └── README.md
└── tests/
    ├── test_health.py
    ├── test_plume_engine.py
    ├── test_spatial_engine.py
    ├── test_api_contract.py
    └── test_integration.py
```

Struktur tersebut adalah usulan. Antigravity harus menyesuaikannya
dengan repository aktual dan menghindari duplikasi modul yang sudah ada.

## 4.2 MAGMA Indonesia Integration

**Status: belum ditemukan integrasi live.**

Data yang dibutuhkan: - daftar gunung api; - identitas dan koordinat
gunung; - status aktivitas; - laporan erupsi terbaru; - waktu
kejadian/laporan; - tinggi kolom abu jika tersedia; - kode warna VONA
jika tersedia; - riwayat laporan.

Usulan endpoint internal: - `GET /api/volcanoes` -
`GET /api/volcanoes/{volcano_id}` - `GET /api/eruptions/latest` -
`GET /api/eruptions/history/{volcano_id}`

Yang perlu diteliti Antigravity: - sumber dan URL MAGMA yang benar-benar
dapat diakses; - format respons aktual; - apakah tersedia API publik
atau perlu mekanisme pengambilan data lain yang diizinkan; - mapping
identitas gunung dari sumber MAGMA ke ID internal; - perilaku ketika
MAGMA tidak dapat diakses; - apakah laporan merupakan laporan aktivitas,
erupsi, atau VONA; jangan menyamakan ketiganya.

Jangan membuat endpoint eksternal atau struktur respons MAGMA
berdasarkan tebakan. Verifikasi sumber aktual terlebih dahulu.

## 4.3 Open-Meteo Weather Integration

**Status: belum ditemukan integrasi live.**

Backend perlu mengambil: - koordinat gunung; - wind direction; - wind
speed; - timestamp data; - pressure level yang dipilih berdasarkan
tinggi kolom abu.

Rancangan awal pada dokumen: - 850 hPa untuk tinggi kolom abu \< 2 km; -
700 hPa untuk 2--4 km; - 500 hPa untuk \> 5 km.

**Konflik yang harus diselesaikan:** - Aturan frontend
`src/lib/rules.ts` saat ini memakai 700 hPa untuk 2--5 km. - Dokumen
Word menyebut 2--4 km dan \>5 km, sehingga rentang 4--5 km belum
memiliki aturan eksplisit.

Jangan diam-diam memilih salah satu. Dokumentasikan keputusan dan buat
satu fungsi pemilihan pressure level yang dipakai live maupun simulasi.

Usulan endpoint internal: - `GET /api/weather/wind?volcano_id={id}` -
atau data angin dikembalikan sebagai bagian dari endpoint analisis
utama.

Validasi: - satuan arah angin; - satuan kecepatan; - arti wind direction
dari API (arah asal angin atau arah tujuan); - konversi satuan sebelum
perhitungan plume; - timestamp dan timezone; - nilai kosong dan respons
API tidak lengkap.

## 4.4 Open-Meteo Air Quality Integration

**Status: belum ditemukan integrasi live.**

Backend perlu: 1. Menerima koordinat titik yang akan diperiksa. 2.
Meminta PM10 dan PM2.5 dari Open-Meteo. 3. Memvalidasi nilai dan
timestamp. 4. Mengembalikan sumber dan waktu data. 5. Menangani nilai
tidak tersedia. 6. Menggunakan cache.

Usulan endpoint: - `GET /api/air-quality?latitude={lat}&longitude={lon}`

Pertanyaan desain: - Apakah data kualitas udara diambil untuk centroid
kecamatan, titik representatif kecamatan, atau beberapa titik? - Apakah
satu request per kecamatan akan terlalu banyak? - Bisakah titik-titik
wilayah di-batch atau dikelola dengan cache? - Bagaimana membedakan
hasil kualitas udara aktual dari estimasi dampak abu?

**Penting:** PM10/PM2.5 dari Open-Meteo merupakan data kualitas udara
pada lokasi dan waktu tertentu. Jangan mengklaim bahwa seluruh
konsentrasi tersebut berasal dari abu erupsi. Jangan membuat nilai PM
sintetis seolah-olah merupakan hasil API.

## 4.5 Plume Engine Python

**Status: belum ditemukan sebagai engine backend; perhitungan prototipe
masih ada di frontend.**

Referensi logika saat ini: - `frontend/frontend/src/lib/analysis.ts` -
`frontend/frontend/src/lib/rules.ts` -
`frontend/frontend/src/lib/geo.ts`

Perlu dibuat atau dipindahkan menjadi engine Python yang: 1. Menerima
koordinat sumber erupsi. 2. Menerima tinggi kolom abu. 3. Memilih
pressure level. 4. Menerima arah dan kecepatan angin. 5. Menentukan arah
gerak plume. 6. Menghitung panjang plume untuk +1, +2, +3 jam. 7.
Membentuk tiga geometri. 8. Menghasilkan GeoJSON EPSG:4326. 9.
Memvalidasi geometri sebelum dikirim ke GIS engine.

Rumus dasar yang direncanakan dokumen: - arah gerak = arah angin
meteorologi + 180 derajat, modulo 360; - jarak tempuh = kecepatan angin
× waktu.

Hal yang harus diputuskan: - satuan kecepatan harus konsisten (misalnya
km/jam); - apakah model memakai satu arah dan kecepatan angin konstan
selama horizon 1--3 jam; - bagaimana bentuk lebar/kerucut plume
ditentukan; - bagaimana menangani angin 0 atau data angin tidak
tersedia; - bagaimana menangani perubahan arah/kecepatan pada beberapa
pressure level; - bagaimana menghindari geometri invalid; - bagaimana
menangani jarak dan geometri di koordinat geografis.

**Jangan mengklaim hasil sebagai simulasi fisika atmosfer yang akurat.**
Ini merupakan model geometri/rule-based sesuai ruang lingkup rancangan.

## 4.6 Integrasi GIS Existing

**Status: modul GIS tersedia, integrasi API belum ditemukan.**

File: - `script/analisis_dampak_bandara.py` -
`script/ambil_data_kec.py` - `script/eksport.py`

Fungsi utama yang harus dipakai: `run_ash_impact_analysis()`

Alur yang diharapkan: 1. Plume Engine menghasilkan GeoJSON. 2. Backend
mengirim GeoJSON ke fungsi GIS. 3. GIS memvalidasi/memperbaiki geometri.
4. GIS memeriksa intersection dengan kecamatan. 5. GIS memeriksa
jarak/intersection dengan bandara. 6. Backend mengubah hasil ke JSON
yang aman untuk FastAPI. 7. Frontend menerima GeoJSON dan ringkasan.

Perhatian: - `GeoDataFrame` tidak boleh langsung dikirim sebagai JSON
tanpa serialisasi. - Pastikan output memiliki CRS yang benar. - Pastikan
urutan koordinat GeoJSON adalah `[longitude, latitude]`. - Pastikan
operasi luas menggunakan proyeksi metrik sebagaimana modul GIS. - Jangan
memuat dataset 90 MB berulang kali untuk setiap request. - Pertimbangkan
load-on-startup dan spatial index jika layak. - Tangani kondisi file
kecamatan tidak tersedia dengan pesan error yang jelas.

Data batas kecamatan: - File target:
`data/raw/batas_kecamatan_jatim.geojson`. - File tidak disertakan di
Git. - Script pengunduh tersedia: `script/ambil_data_kec.py`. -
Deployment harus menyediakan file ini atau mekanisme pengadaan yang
tervalidasi.

Data bandara: - `data/raw/bandara_jatim.json`. - Handoff GIS menyebut 12
bandara di Jawa Timur.

**Perbedaan yang harus diperiksa:** dokumen rancangan fitur menyebut
lima bandara (Juanda, Abdul Rachman Saleh, Banyuwangi, Dhoho,
Notohadinegoro), sedangkan handoff GIS menyebut 12 bandara. Tentukan
apakah sistem memakai seluruh 12 bandara sebagai dataset analisis dan
menampilkan subset tertentu, atau menggunakan daftar yang sama. Jangan
menghapus data bandara tanpa keputusan.

## 4.7 Impact Classification Engine

**Status: aturan sudah ada di frontend, backend belum menjadi sumber
utama.**

Referensi: - `frontend/frontend/src/lib/rules.ts`

Aturan rancangan Word: - Zona Tinggi: masuk poligon +1 jam atau PM10 \>
150 µg/m³. - Zona Sedang: masuk poligon +2 jam atau PM10 51--150
µg/m³. - Zona Rendah: masuk poligon +3 jam dan PM10 ≤ 50 µg/m³.

Frontend saat ini juga memiliki kategori `UNKNOWN` dan `NONE`, serta
memilih tingkat tertinggi dari beberapa pemicu.

Tugas: - pindahkan/implementasikan aturan ke Python; - pertahankan
alasan pemicu (`triggers`); - bedakan `UNKNOWN` dari `NONE`; - data PM10
yang hilang tidak boleh dianggap nol; - berikan rekomendasi mitigasi
sesuai zona; - pastikan urutan prioritas dan kondisi batas konsisten
dengan test yang ada.

Buat unit test untuk: - PM10 tepat 50; - PM10 51; - PM10 tepat 150; -
PM10 di atas 150; - masuk +1 jam; - masuk +2 jam; - masuk +3 jam tanpa
PM10; - PM10 tidak tersedia; - lokasi di luar semua poligon.

## 4.8 ETA Engine

**Status: ada perhitungan sederhana di frontend, perlu validasi dan
penyelarasan.**

Frontend saat ini menghitung ETA dengan pendekatan jarak sumber dibagi
kecepatan angin.

Hal yang perlu dianalisis: - ETA berdasarkan jarak radial belum tentu
sama dengan ETA sepanjang sumbu plume. - Pastikan titik
kecamatan/bandara yang dihitung memang berada pada arah plume. -
Tentukan titik representatif wilayah (misalnya centroid atau titik di
dalam polygon). - Jika data angin tidak tersedia atau kecepatan nol, ETA
harus `null`/tidak tersedia, bukan angka palsu. - Jelaskan bahwa ETA
adalah estimasi model.

## 4.9 Aviation Risk Engine

**Status: sebagian analisis spasial tersedia; klasifikasi risiko
operasional perlu dipastikan.**

Modul GIS telah mendukung analisis titik bandara terhadap poligon, jarak
ke plume, dan jarak ke sumber.

Yang perlu ditambahkan/ditinjau: - status bandara terdampak secara
geografis; - jarak bandara ke plume; - jarak ke sumber; - kode VONA
terkait; - status risiko yang ditampilkan; - timestamp data; -
penjelasan dasar penetapan status.

**Penting:** intersection poligon bukan keputusan operasional
penerbangan. VONA dan informasi otoritas penerbangan harus ditampilkan
sebagai konteks terpisah. Jangan menyatakan bandara ditutup atau
penerbangan tidak aman hanya berdasarkan intersection model.

## 4.10 Simulation API

**Status: UI dan validasi parameter ada di frontend; endpoint backend
belum ditemukan.**

Referensi: - `frontend/frontend/src/pages/Simulation.tsx` -
`frontend/frontend/src/services/index.ts` -
`frontend/frontend/src/context/AppContext.tsx`

Usulan: - `POST /api/simulation`

Input konseptual: - `volcano_id` - `column_height_km` -
`wind_direction` - `wind_speed` - `hours` (1, 2, 3)

Alur: 1. Validasi input. 2. Ambil koordinat gunung dari data referensi.
3. Gunakan parameter angin simulasi jika diberikan. 4. Gunakan Plume
Engine yang sama dengan mode live. 5. Jalankan GIS engine yang sama. 6.
Jalankan klasifikasi dampak. 7. Kembalikan hasil dengan
`mode: "simulation"`.

Mode simulasi harus dapat berjalan walaupun tidak ada erupsi aktif.
Hasil simulasi tidak boleh tercampur dengan data live.

Pertimbangkan apakah simulasi mengizinkan override arah/kecepatan angin,
atau hanya kecepatan angin seperti uraian fitur. Samakan dengan UI dan
kontrak API aktual.

## 4.11 Cache, Timeout, Retry, dan Fallback

**Status: belum ditemukan implementasi cache backend.**

Rancangan Word meminta in-memory cache 5--10 menit.

Tambahkan: - cache data MAGMA; - cache data angin; - cache kualitas
udara; - timeout HTTP; - retry terbatas untuk error sementara; -
penanganan rate limit; - fallback data terakhir jika sesuai; - timestamp
data sumber; - status `LIVE`, `STALE`, `SIMULATION`, atau `UNAVAILABLE`.

Aturan penting: - data cache lama harus ditandai `STALE`; - jangan
memberi label LIVE pada data yang berasal dari mock; - jangan
menyamarkan kegagalan API dengan angka buatan; - fallback mock hanya
boleh digunakan jika mode demo dipilih secara eksplisit.

## 4.12 Frontend--Backend Integration

**Status: belum ditemukan integrasi REST API.**

File utama untuk diperbarui: -
`frontend/frontend/src/services/index.ts` -
`frontend/frontend/src/context/AppContext.tsx` - halaman yang
menggunakan service volcano/weather/impact/airport/simulation.

Tugas: - buat konfigurasi `VITE_API_BASE_URL`; - buat HTTP client
terpusat; - mapping response API ke TypeScript types; - atur loading,
error, empty, stale, dan simulation states; - gunakan service API untuk
mode live; - pertahankan mock service untuk demo; - hindari pemanggilan
API langsung tersebar di setiap komponen; - jangan biarkan frontend
menghitung ulang hasil plume pada mode live.

Sebaiknya buat pilihan konfigurasi yang eksplisit: - `live`: menggunakan
FastAPI; - `demo`: menggunakan mock service.

Jangan otomatis berpindah dari live ke mock tanpa memberi tahu pengguna
bahwa data yang tampil bukan data live.

------------------------------------------------------------------------

# 5. Usulan Endpoint REST API

Endpoint berikut adalah usulan awal dan perlu diselaraskan dengan
kebutuhan halaman frontend.

  -------------------------------------------------------------------------------
  Method                  Endpoint                        Kegunaan
  ----------------------- ------------------------------- -----------------------
  GET                     `/api/health`                   Status backend dan
                                                          dependency penting

  GET                     `/api/volcanoes`                Daftar gunung api

  GET                     `/api/volcanoes/{id}`           Detail gunung api

  GET                     `/api/eruptions/latest`         Laporan terbaru

  GET                     `/api/eruptions/history/{id}`   Riwayat laporan

  GET                     `/api/weather/wind`             Data angin berdasarkan
                                                          gunung/pressure level

  GET                     `/api/air-quality`              PM10/PM2.5 berdasarkan
                                                          koordinat

  GET                     `/api/airports`                 Daftar bandara

  GET                     `/api/areas`                    Referensi wilayah

  GET                     `/api/dispersion`               Analisis sebaran mode
                                                          live

  POST                    `/api/simulation`               Analisis skenario
                                                          simulasi
  -------------------------------------------------------------------------------

Pertimbangkan endpoint analisis utama yang mengembalikan satu paket data
untuk dashboard, misalnya:

`GET /api/dispersion?volcano_id=semeru`

Respons konseptual:

``` json
{
  "mode": "live",
  "generated_at": "ISO-8601 timestamp",
  "source_status": {
    "magma": "LIVE",
    "weather": "LIVE",
    "air_quality": "LIVE"
  },
  "volcano": {},
  "eruption": {},
  "wind": {},
  "dispersion": {
    "pressure_hpa": 700,
    "polygons": {
      "1": {},
      "2": {},
      "3": {}
    }
  },
  "affected_areas": [],
  "airports": [],
  "air_quality": [],
  "summary": {}
}
```

Ini hanya kontrak awal. Sesuaikan dengan `src/types.ts` dan kebutuhan
komponen frontend. Jangan mengarang field yang tidak dipakai atau tidak
dapat dihasilkan.

Semua waktu sebaiknya menggunakan ISO-8601 dengan timezone yang
eksplisit. Semua geometri GeoJSON harus konsisten menggunakan EPSG:4326
dan koordinat `[longitude, latitude]`.

------------------------------------------------------------------------

# 6. Hal yang Perlu Diputuskan Sebelum Implementasi

Antigravity diminta mengidentifikasi dan melaporkan konflik berikut
sebelum mengubah kode:

1.  **Pressure level:** Word menyebut 700 hPa untuk 2--4 km, sedangkan
    frontend memakai 2--5 km. Apa aturan untuk 4--5 km?
2.  **Bandara:** Word menyebut lima bandara utama, handoff GIS menyebut
    12 bandara. Bagaimana cakupan final?
3.  **Batas wilayah:** dashboard memiliki GeoJSON kabupaten/kota,
    sedangkan analisis GIS membutuhkan GeoJSON kecamatan. Pastikan file
    kecamatan tersedia di runtime.
4.  **Sumber data erupsi:** verifikasi endpoint/sumber MAGMA dan format
    aktualnya.
5.  **Air quality sampling:** tentukan titik pengambilan PM10/PM2.5
    untuk tiap kecamatan.
6.  **ETA:** tentukan metode ETA yang konsisten dengan geometri plume.
7.  **VONA dan risiko bandara:** pisahkan status VONA dari status
    intersection spasial.
8.  **Mode live dan demo:** tentukan bagaimana pengguna mengetahui
    sumber data yang sedang digunakan.
9.  **Angin simulasi:** pastikan parameter simulasi sesuai dengan
    kontrol yang tersedia di frontend.
10. **Deployment:** tentukan bagaimana file GeoJSON kecamatan yang besar
    disediakan pada server.

Jangan menyelesaikan konflik dengan asumsi diam-diam. Berikan
rekomendasi, jelaskan dampaknya, dan tandai keputusan yang membutuhkan
persetujuan tim.

# 7. Rekomendasi Prioritas Implementasi

## P0 --- Fondasi backend

-   [ ] Audit ulang repository dan dependency.
-   [ ] Buat FastAPI application.
-   [ ] Buat `/api/health`.
-   [ ] Konfigurasi CORS.
-   [ ] Buat konfigurasi environment.
-   [ ] Buat Pydantic schemas.
-   [ ] Pastikan Swagger tersedia.

**Kriteria selesai:** server berjalan dan frontend dapat mengakses
health endpoint.

## P1 --- Data eksternal

-   [ ] Verifikasi sumber MAGMA.
-   [ ] Implementasi MAGMA service.
-   [ ] Implementasi Open-Meteo Weather service.
-   [ ] Implementasi Open-Meteo Air Quality service.
-   [ ] Tambahkan timeout dan error handling.
-   [ ] Tambahkan in-memory cache.
-   [ ] Tambahkan status dan timestamp sumber data.

**Kriteria selesai:** backend dapat mengambil dan menormalisasi data
eksternal dengan penanganan kegagalan.

## P2 --- Engine analisis

-   [ ] Implementasi Plume Engine Python.
-   [ ] Implementasi pemilihan pressure level.
-   [ ] Validasi GeoJSON.
-   [ ] Integrasi `run_ash_impact_analysis()`.
-   [ ] Pastikan file batas kecamatan tersedia.
-   [ ] Implementasi klasifikasi zona.
-   [ ] Implementasi ETA.
-   [ ] Implementasi analisis bandara.

**Kriteria selesai:** input koordinat, tinggi abu, dan angin
menghasilkan tiga GeoJSON plume serta hasil analisis kecamatan dan
bandara.

## P3 --- Simulation

-   [ ] Implementasi `POST /api/simulation`.
-   [ ] Validasi input.
-   [ ] Gunakan Plume Engine dan GIS Engine yang sama dengan live.
-   [ ] Beri penanda mode simulasi.
-   [ ] Uji skenario tanpa erupsi aktif.

**Kriteria selesai:** simulasi dapat menghasilkan output analisis
lengkap tanpa bergantung pada erupsi aktif.

## P4 --- Integrasi frontend

-   [ ] Buat HTTP client.
-   [ ] Buat API service.
-   [ ] Sinkronkan TypeScript types dengan response backend.
-   [ ] Hubungkan halaman monitoring.
-   [ ] Hubungkan peta dan slider horizon.
-   [ ] Hubungkan impact report.
-   [ ] Hubungkan aviation monitor.
-   [ ] Hubungkan location checker.
-   [ ] Hubungkan simulation center.
-   [ ] Pertahankan mode demo secara eksplisit.

**Kriteria selesai:** mode live menampilkan data dari backend, sedangkan
mode demo menggunakan mock.

## P5 --- Testing dan deployment

-   [ ] Unit test Plume Engine.
-   [ ] Unit test classification.
-   [ ] Unit test GIS.
-   [ ] API tests.
-   [ ] Integration tests FE--BE.
-   [ ] Uji API eksternal gagal.
-   [ ] Uji file kecamatan tidak tersedia.
-   [ ] Uji GeoJSON invalid.
-   [ ] Uji simulasi.
-   [ ] Siapkan deployment backend.
-   [ ] Siapkan konfigurasi frontend production.

**Kriteria selesai:** alur inti dapat dijalankan end-to-end dan status
sumber data ditampilkan secara jujur.

------------------------------------------------------------------------

# 8. Acceptance Criteria / Definisi Selesai

Backend belum boleh dianggap selesai hanya karena server FastAPI
berhasil dijalankan.

Minimal, seluruh alur berikut harus berhasil:

1.  Frontend meminta daftar gunung api dari backend.
2.  Backend mengambil atau mengembalikan data gunung dengan status
    sumber yang jelas.
3.  Backend memperoleh data erupsi/VONA jika tersedia.
4.  Backend memilih pressure level sesuai aturan yang telah disepakati.
5.  Backend memperoleh data angin.
6.  Plume Engine menghasilkan poligon +1, +2, +3 jam.
7.  GIS Engine mendeteksi kecamatan dan bandara yang bersinggungan.
8.  Backend memperoleh data PM10/PM2.5 atau menyatakan data tidak
    tersedia.
9.  Classification Engine menentukan zona dan alasan klasifikasi.
10. Backend mengembalikan GeoJSON dan ringkasan JSON.
11. Frontend menampilkan hasil pada peta, daftar dampak, dan panel
    bandara.
12. Slider +1/+2/+3 jam mengganti layer yang ditampilkan.
13. Simulation API menghasilkan analisis tanpa erupsi aktif.
14. Kegagalan API eksternal tidak menyebabkan aplikasi crash.
15. Data mock, live, stale, dan simulation tidak tertukar.
16. Swagger mendokumentasikan endpoint yang benar-benar tersedia.

------------------------------------------------------------------------

# 9. Instruksi Kerja untuk Antigravity

Gunakan instruksi berikut sebagai pedoman saat bekerja pada repository:

1.  **Baca seluruh repository terlebih dahulu**, terutama:

    -   `README.md`
    -   `handoff_be_fe.txt`
    -   `script/analisis_dampak_bandara.py`
    -   `script/ambil_data_kec.py`
    -   `frontend/frontend/src/services/index.ts`
    -   `frontend/frontend/src/services/mock.ts`
    -   `frontend/frontend/src/types.ts`
    -   `frontend/frontend/src/context/AppContext.tsx`
    -   `frontend/frontend/src/lib/analysis.ts`
    -   `frontend/frontend/src/lib/rules.ts`
    -   seluruh halaman yang menggunakan service tersebut.

2.  Cocokkan source code dengan dokumen rancangan V.1.3.

3.  Buat laporan audit singkat berisi:

    -   file yang sudah ada;
    -   fungsi yang sudah bekerja;
    -   fungsi yang masih mock;
    -   komponen backend yang belum ada;
    -   konflik spesifikasi;
    -   risiko teknis.

4.  **Jangan langsung menghapus atau menulis ulang frontend.**
    Pertahankan tampilan dan komponen yang sudah ada.

5.  **Jangan membuat ulang GIS engine** sebelum memeriksa seluruh fungsi
    yang tersedia di `script/analisis_dampak_bandara.py`.

6.  Jangan menganggap output dalam folder `output/` sebagai data live
    atau endpoint backend.

7.  Buat backend secara bertahap mulai dari P0. Setelah setiap tahap:

    -   jalankan aplikasi;
    -   jalankan test;
    -   periksa error;
    -   laporkan file yang dibuat/diubah;
    -   jelaskan cara menjalankan dan menguji.

8.  Jangan mengarang endpoint MAGMA, nilai cuaca, PM10/PM2.5, atau
    status VONA. Verifikasi sumber data dan tampilkan status unavailable
    bila sumber tidak dapat diakses.

9.  Jangan mengubah aturan domain seperti pressure level, klasifikasi
    zona, atau jumlah bandara tanpa mendokumentasikan konflik dan alasan
    perubahan.

10. Jaga agar backend menjadi sumber hasil analisis utama untuk mode
    live. Frontend hanya bertugas mengirim parameter, mengelola
    interaksi, dan memvisualisasikan hasil.

11. Gunakan environment variable untuk URL backend dan konfigurasi
    deployment. Jangan commit secret atau credential.

12. Setelah implementasi, berikan:

    -   struktur folder akhir;
    -   daftar endpoint;
    -   contoh request dan response;
    -   daftar file yang dibuat/diubah;
    -   hasil test;
    -   instruksi menjalankan backend dan frontend;
    -   daftar pekerjaan yang masih belum selesai.

------------------------------------------------------------------------

# 10. Pertanyaan Brainstorming yang Perlu Dijawab

Sebelum atau selama implementasi, Antigravity perlu memberi rekomendasi
untuk pertanyaan ini:

-   Apakah endpoint analisis utama sebaiknya mengembalikan semua data
    dalam satu request, atau dipisah menjadi beberapa endpoint?
-   Bagaimana menghindari pemanggilan Open-Meteo berulang untuk ratusan
    kecamatan?
-   Bagaimana cara paling aman memuat GeoJSON kecamatan berukuran besar?
-   Apakah spatial index sudah digunakan secara efektif oleh modul GIS?
-   Bagaimana memastikan perhitungan plume frontend dan backend tidak
    berbeda?
-   Bagaimana mengelola data live ketika salah satu API eksternal gagal?
-   Bagaimana membedakan data kualitas udara aktual dengan potensi
    dampak abu?
-   Bagaimana menyajikan risiko bandara tanpa memberikan klaim
    operasional penerbangan yang tidak didukung?
-   Bagaimana menyimpan cache agar tidak membebani server?
-   Apa batasan performa yang perlu diuji untuk seluruh kecamatan Jawa
    Timur?
-   Bagaimana memastikan aplikasi tetap dapat didemonstrasikan dalam
    mode simulasi?

# 11. Hasil Akhir yang Diharapkan

Hasil akhir yang diinginkan bukan sekadar backend FastAPI yang hidup,
melainkan integrasi end-to-end:

``` text
MAGMA + Open-Meteo
        │
        ▼
     FastAPI
        │
        ▼
   Plume Engine
        │
        ▼
 Existing GIS Module
        │
        ▼
Impact + ETA + Airport Analysis
        │
        ▼
    JSON / GeoJSON
        │
        ▼
 React + Leaflet Dashboard
```

**Prioritas utama:** bangun backend tanpa merusak frontend yang sudah
ada, gunakan kembali modul GIS yang tersedia, verifikasi seluruh sumber
data, dan pastikan hasil live serta simulasi dapat dibedakan dengan
jelas.

**Catatan keselamatan produk:** seluruh hasil adalah estimasi model
untuk demonstrasi dan dukungan informasi. Tampilkan disclaimer agar
pengguna tetap mengikuti informasi resmi PVMBG, BMKG, BPBD, dan otoritas
penerbangan.
