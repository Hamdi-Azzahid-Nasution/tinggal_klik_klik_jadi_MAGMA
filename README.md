# tinggal_klik_klik_jadi_MAGMA

Sistem analisis spasial dan pemetaan dampak sebaran abu vulkanik terhadap **bandara** dan **wilayah administratif (kabupaten/kota & kecamatan)** di **Jawa Timur**.

---

## Arsitektur & Pembagian Peran Tim

Proyek ini memisahkan pemrosesan pemodelan erupsi, analisis spasial, dan antarmuka pengguna ke dalam tiga peran utama:

1. **Backend (BE)**
   * Mengolah data histori/aktivitas erupsi dan memodelkan area poligon sebaran abu vulkanik dalam format GeoJSON (`Polygon` / `MultiPolygon`, CRS `EPSG:4326` `[longitude, latitude]`).
   * Memanggil fungsi inti GIS (`run_ash_impact_analysis`) untuk mendapatkan kalkulasi dampak spasial.
2. **GIS / Spasial**
   * Melakukan validasi dan perbaikan geometri poligon sebaran abu (`make_valid`).
   * Menghitung dampak terhadap **12 bandara** di Jawa Timur (status irisan poligon, jarak ke tepi *plume*, jarak ke sumber erupsi, dan wilayah administratif).
   * Menghitung dampak pada **level kecamatan** di Jawa Timur (daftar kecamatan terdampak, luas total wilayah, luas area terdampak, serta rasio persentase terdampak menggunakan proyeksi metrik `EPSG:32749` / UTM Zone 49S).
3. **Frontend (FE)**
   * Menampilkan visualisasi peta interaktif (poligon abu, titik bandara, dan poligon kecamatan terdampak) serta ringkasan data berbasis JSON/GeoJSON.

---

## Struktur Direktori

```text
tinggal_klik_klik_jadi_MAGMA/
├── data/
│   └── raw/
│       ├── bandara_jatim.json             # Data referensi 12 bandara di Jawa Timur
│       ├── jatim.geojson                  # Batas administratif kabupaten/kota Jawa Timur
│       └── batas_kecamatan_jatim.geojson  # Batas kecamatan Jatim (~90 MB, di-ignore di Git)
├── output/
│   ├── dampak_bandara.json                # Hasil analisis dampak bandara (JSON)
│   ├── dampak_bandara.geojson             # Hasil analisis dampak bandara (GeoJSON)
│   ├── kecamatan_terdampak.json           # Ringkasan kecamatan terdampak (JSON)
│   ├── kecamatan_terdampak.geojson        # Geometri wilayah kecamatan terdampak (GeoJSON)
│   └── peta_dampak_bandara.html           # Peta interaktif pratinjau (Folium)
├── script/
│   ├── analisis_dampak_bandara.py         # Modul utama GIS (entry point untuk BE)
│   ├── ambil_data_kec.py                  # Skrip pengunduh & penggabung batas kecamatan Jatim
│   └── eksport.py                         # Skrip bantu ekspor hasil analisis
├── testing/
│   ├── uji_gabungan.py                    # Pengujian end-to-end (validasi + bandara + kecamatan)
│   ├── uji_kec_terdampak.py               # Pengujian deteksi dampak level kecamatan
│   └── uji_validasi_be.py                 # Pengujian validasi input poligon dari BE
├── .gitignore
├── handoff_be_fe.txt                      # Catatan kontrak integrasi BE - GIS - FE
└── README.md
```

---

## Instalasi & Setup Awal

### 1. Kebutuhan Lingkungan (Python 3.10+)
Install library spasial yang diperlukan:

```bash
pip install geopandas shapely folium pandas
```

### 2. Menyiapkan Data Batas Kecamatan (`batas_kecamatan_jatim.geojson`)
File `data/raw/batas_kecamatan_jatim.geojson` berukuran ~90 MB sehingga tidak ikut di-commit ke repositori GitHub. Sebelum menjalankan analisis kecamatan pada mesin baru:

* **Opsi A (Salin Manual):** Salin file `batas_kecamatan_jatim.geojson` langsung ke folder `data/raw/`.
* **Opsi B (Generate Ulang):** Jalankan skrip pengunduh batas kecamatan satu kali dari root proyek:
  ```bash
  python script/ambil_data_kec.py
  ```

---

## Cara Menggunakan Modul GIS (Integrasi Backend)

Backend cukup mengimpor dan memanggil fungsi satu pintu `run_ash_impact_analysis` dari `script/analisis_dampak_bandara.py`:

```python
from script.analisis_dampak_bandara import run_ash_impact_analysis

# Contoh poligon sebaran abu dari model BE (EPSG:4326: [lon, lat])
plume_geojson = {
    "type": "Polygon",
    "coordinates": [[
        [112.922, -8.108],
        [113.250, -7.850],
        [113.380, -7.950],
        [113.050, -8.220],
        [112.922, -8.108],
    ]],
}

hasil = run_ash_impact_analysis(
    ash_polygon_geojson=plume_geojson,
    source_coord_lon_lat=[112.922, -8.108],  # Opsional; otomatis pakai centroid jika None
)

# Akses hasil siap API (JSON-serializable)
data_bandara = hasil["airports"]["records"]
data_kecamatan = hasil["districts"]["summary_records"]
```

### Parameter `run_ash_impact_analysis(...)`
| Parameter | Tipe | Keterangan |
| :--- | :--- | :--- |
| `ash_polygon_geojson` | `dict` (wajib) | Objek GeoJSON bertipe `"Polygon"` atau `"MultiPolygon"` dalam derajat (`EPSG:4326`). |
| `source_coord_lon_lat` | `list[float]` / `None` | Koordinat pusat erupsi `[longitude, latitude]`. Jika `None`, otomatis dihitung dari *centroid* poligon. |
| `airports_json_path
