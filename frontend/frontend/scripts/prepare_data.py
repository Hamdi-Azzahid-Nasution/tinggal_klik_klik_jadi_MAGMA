"""Siapkan data statis frontend dari data/raw (jalankan dari folder frontend/):
    python scripts/prepare_data.py
- public/data/jatim-kabkota.geojson : batas kab/kota disederhanakan (ringan untuk browser)
- src/data/places.json              : titik wilayah (kecamatan) + kab/kota hasil point-in-polygon
Koordinat kecamatan PERKIRAAN, wajib diverifikasi sumber otoritatif."""
import json
from pathlib import Path
from shapely.geometry import shape, Point, mapping

ROOT = Path(__file__).resolve().parents[2]
fc = json.loads((ROOT / "data/raw/jatim.geojson").read_text(encoding="utf-8"))

def rnd(o):
    if isinstance(o, float): return round(o, 4)
    if isinstance(o, (list, tuple)): return [rnd(x) for x in o]
    return o

feats, geoms = [], []
for f in fc["features"]:
    g = shape(f["geometry"]).simplify(0.004, preserve_topology=True)
    geoms.append((f["properties"]["NAME_2"], g))
    feats.append({"type": "Feature",
                  "properties": {"NAME_2": f["properties"]["NAME_2"], "TYPE_2": f["properties"]["TYPE_2"]},
                  "geometry": {"type": mapping(g)["type"], "coordinates": rnd(mapping(g)["coordinates"])}})
out = ROOT / "frontend/public/data/jatim-kabkota.geojson"
out.write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")), encoding="utf-8")
print("boundaries:", out.stat().st_size // 1024, "KB")

# (nama, lat, lon) -- perkiraan
P = [
 ("Candipuro",-8.170,113.030),("Pasirian",-8.220,113.080),("Pronojiwo",-8.210,112.920),
 ("Tempursari",-8.250,112.960),("Senduro",-8.080,113.120),("Gucialit",-8.070,113.190),
 ("Lumajang",-8.133,113.222),("Tempeh",-8.180,113.270),("Klakah",-8.020,113.250),
 ("Tumpang",-8.000,112.760),("Poncokusumo",-7.990,112.820),("Ampelgading",-8.220,112.800),
 ("Dampit",-8.200,112.750),("Tosari",-7.940,112.900),("Tutur",-7.950,112.760),
 ("Sukapura",-7.950,113.170),("Probolinggo",-7.750,113.215),("Pasuruan",-7.645,112.907),
 ("Malang",-7.980,112.630),("Batu",-7.870,112.525),("Ngancar",-7.920,112.280),
 ("Kepung",-7.850,112.250),("Puncu",-7.880,112.220),("Ngantang",-7.830,112.330),
 ("Kediri",-7.820,112.010),("Blitar",-8.098,112.165),("Glenmore",-8.330,114.080),
 ("Kalibaru",-8.280,114.040),("Licin",-8.200,114.290),("Songgon",-8.300,114.200),
 ("Banyuwangi",-8.219,114.369),("Sempol",-8.000,114.150),("Bondowoso",-7.913,113.821),
 ("Silo",-8.200,113.850),("Jember",-8.170,113.700),
]
places, bad = [], []
for i, (n, lat, lon) in enumerate(P):
    kab = next((k for k, g in geoms if g.contains(Point(lon, lat))), None)
    if kab is None:
        kab = min(geoms, key=lambda kg: kg[1].distance(Point(lon, lat)))[0]; bad.append(n)
    places.append({"id": f"p{i+1:02d}", "name": n, "kabupaten": kab, "lat": lat, "lng": lon,
                   **({"noAq": True} if n == "Puncu" else {})})
(ROOT / "frontend/src/data/places.json").write_text(json.dumps(places, ensure_ascii=False, indent=1), encoding="utf-8")
print("places:", len(places), "| titik di luar poligon (dipetakan ke kab terdekat):", bad)
