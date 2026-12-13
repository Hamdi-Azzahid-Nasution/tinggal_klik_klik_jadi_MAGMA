# Historical Case Feasibility: Semeru Eruption (4 December 2021)

Direktori ini menyimpan data akuisisi, metadata provenance, kronologi UTC (`event_timeline.csv`), dan skrip preprocessing untuk studi kasus erupsi Gunung Semeru pada 4 Desember 2021.

## Status Akuisisi Saat Ini
- **ERA5 (`reanalysis-era5-pressure-levels`):** `BLOCKED_CDS_CREDENTIALS_REQUIRED` (`cdsapi` dan `~/.cdsapirc` belum tersedia; spesifikasi request disimpan di `metadata/era5_request.json`).
- **Darwin VAAC via GDACS:** `PARTIAL_SUMMARY_ACQUIRED` (ringkasan 18 advisory diekstrak ke `processed/gdacs_advisory_summaries.json`; teks mentah GTS `<pre_gts>` dimuat dinamis oleh JS di halaman GDACS).
- **Smithsonian GVP:** `BLOCKED_HTTP_403` saat pengambilan otomatis.
- **Himawari-8 (JMA):** `ACCESS_REQUIRES_ACCOUNT` (memerlukan akun JAXA/DIAS/CEReS/NICT).

## Catatan Vertikal Penting
VAAC melaporkan awan abu pada **FL300 (~9.000 m)** dan **FL500 (~15.000 m)**, sedangkan Plume Engine MVP saat ini memetakan seluruh altitude `> 5.000 m ASL` ke **500 hPa (~5.8 km)**. Perbedaan representasi vertikal ini merupakan temuan metodologis penting sebelum validasi empiris dijalankan.
