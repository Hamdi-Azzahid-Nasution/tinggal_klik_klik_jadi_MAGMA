import json
import time
from pathlib import Path
import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import shape

CDN_BASE = "https://cdn.jsdelivr.net/gh/mohdlabib/leafletMAP@master"
INDEX_URL = f"{CDN_BASE}/map_index.json"
CACHE_DIR = Path("data/raw/cache_kec_jatim")
OUT_GEOJSON = Path("data/raw/batas_kecamatan_jatim.geojson")


def load_or_fetch_district(session: requests.Session, dist_id: str, rel_file: str) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / f"{dist_id}.json"

    if cache_file.exists():
        return json.loads(cache_file.read_text(encoding="utf-8"))

    clean_path = rel_file.lstrip("/")
    url = f"{CDN_BASE}/{clean_path}"
    resp = session.get(url, timeout=15)
    resp.raise_for_status()
    gj = resp.json()

    cache_file.write_text(json.dumps(gj, ensure_ascii=False), encoding="utf-8")
    time.sleep(0.02)
    return gj


def main() -> None:
    with requests.Session() as session:
        resp = session.get(INDEX_URL, timeout=20)
        resp.raise_for_status()
        index_data = resp.json()

        prov_list = index_data.get("provinces", index_data) if isinstance(index_data, dict) else index_data
        jatim = next((p for p in prov_list if str(p.get("id")) == "35"), None)
        if not jatim:
            raise ValueError("Data provinsi Jawa Timur (id='35') tidak ditemukan di map_index.json")

        regencies = jatim.get("regencies", [])
        frames = []
        failed = []

        for idx, reg in enumerate(regencies, start=1):
            reg_id = str(reg.get("id", ""))
            reg_name = reg.get("name", "")
            districts = reg.get("districts", [])
            print(f"[{idx}/{len(regencies)}] {reg_name} ({len(districts)} kecamatan)...")

            for dist in districts:
                dist_id = str(dist.get("id", ""))
                dist_name = dist.get("name", "")
                rel_file = dist.get("file", "")
                if not rel_file:
                    continue

                try:
                    gj = load_or_fetch_district(session, dist_id, rel_file)
                    gdf = gpd.GeoDataFrame.from_features(gj.get("features", []), crs="EPSG:4326")
                    if gdf.empty:
                        gdf = gpd.GeoDataFrame([{"geometry": shape(gj)}], crs="EPSG:4326")

                    gdf["kode_kab_kota"] = reg_id
                    gdf["kab_kota"] = reg_name
                    gdf["kode_kecamatan"] = dist_id
                    gdf["kecamatan"] = dist_name
                    frames.append(gdf)
                except KeyboardInterrupt:
                    print("\nProses dihentikan pengguna. Cache yang sudah terunduh tetap tersimpan.")
                    return
                except Exception as exc:
                    failed.append({"kecamatan": dist_name, "file": rel_file, "error": str(exc)})

    if not frames:
        raise RuntimeError("Tidak ada data kecamatan yang berhasil dimuat.")

    merged = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs="EPSG:4326")
    OUT_GEOJSON.parent.mkdir(parents=True, exist_ok=True)
    merged.to_file(OUT_GEOJSON, driver="GeoJSON")

    print(f"\nSelesai! Total kecamatan tergabung: {len(merged)} -> {OUT_GEOJSON}")
    print(f"Jumlah gagal: {len(failed)}")
    if failed:
        print("Contoh gagal:", failed[:5])


if __name__ == "__main__":
    main()