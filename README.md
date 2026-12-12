judul aplikasi : 


Deskripsi Aplikasi 
Aplikasi berbasis web untuk memantau laporan aktivitas erupsi gunung api dan menghasilkan estimasi sebaran abu vulkanik berdasarkan data historis kejadian erupsi, kondisi arah dan kecepatan angin, serta karakteristik gunung api. Hasil estimasi divisualisasikan melalui peta spasial untuk mengidentifikasi desa-desa di Provinsi Jawa Timur yang berpotensi terdampak dalam tiga tingkat paparan.

Dasar Masalah :
•	Ke mana abu vulkanik bergerak dalam 1–3 jam ke depan?
•	Wilayah kecamatan mana saja yang berpotensi terkena hujan abu beserta estimasi waktu tibanya (ETA)?
•	Bagaimana dampak kualitas udara (PM10/PM2.5) dan tindakan mitigasi kesehatan apa yang harus dilakukan?
•	Apakah bandara di sekitar gunung api berisiko terdampak sebaran abu?

Solusi Yang ditawarkan :
Mengintegrasikan MAGMA API (VONA/Erupsi), Open-Meteo Weather API (Angin Atmosfer), Open-Meteo Air Quality API (PM10/PM2.5), dan data spasial wilayah untuk menghasilkan pemodelan vektor sebaran abu (+1, +2, +3 jam), klasifikasi tiga tingkat potensi paparan, rekomendasi kesehatan, serta radar risiko bandara.

Tata Cara Penggunaan :


Dokumentasi source data dan tech stack yang digunakan :

# catatan modul : analisis dampak sebaran abu ke bandara jatim 
file utama : `script/analisis_dampak_bandara.py`
## library yang perlu diinstal 
``` bash pip install geopandas shapely ```
sumber koordinat dan input : titik bandara, poligon & titik sumber abu vulkanik, konversi jarak

cara membaca output : 
* ident & iata_code : kode bandara 
* name : nama bandara 
* in_ash_polygon : true (koordinat bandara bersinggungan/berada di dalam poligon sebaran abu vulkanik)
* distance_to_plume_km : jarak bandara dari polygon abu vulkanik
* distance_to_source_km : jarak lurus bandara ke koordinat sumber abu vulkanik  