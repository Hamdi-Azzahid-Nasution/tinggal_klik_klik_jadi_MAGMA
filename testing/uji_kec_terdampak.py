import json
from pathlib import Path
import geopandas as gpd
import pandas as pd
from shapely.geometry import shape
from shapely.validation import make_valid


def load_district_boundaries(geojson_path: str) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(geojson_path)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    else:
        gdf = gdf.to_crs("EPSG:4326")

    gdf["geometry"] = gdf["geometry"].apply(
        lambda geom: make_valid(geom) if geom is not None and not geom.is_valid else geom
    )
    return gdf


def detect_affected_districts(
    districts_gdf: gpd.GeoDataFrame,
    ash_polygon_geojson: dict,
    district_col: str | None = None,
    regency_col: str | None = None,
    metric_crs: str = "EPSG:32749",
) -> gpd.GeoDataFrame:
    ash_geom = shape(ash_polygon_geojson)
    if not ash_geom.is_valid:
        ash_geom = make_valid(ash_geom)

    mask = districts_gdf.geometry.apply(
        lambda geom: bool(geom is not None and ash_geom.intersects(geom))
    )
    affected = districts_gdf[mask].copy()

    if not affected.empty:
        affected_metric = affected.to_crs(metric_crs)
        ash_metric = gpd.GeoSeries([ash_geom], crs="EPSG:4326").to_crs(metric_crs).iloc[0]

        affected["district_area_km2"] = (affected_metric.geometry.area / 1_000_000.0).round(2)
        affected["affected_area_km2"] = (
            affected_metric.geometry.intersection(ash_metric).area / 1_000_000.0
        ).round(2)
        affected["affected_ratio_pct"] = (
            (affected["affected_area_km2"] / affected["district_area_km2"].replace(0, pd.NA)) * 100.0
        ).fillna(0.0).round(2)
    else:
        affected["district_area_km2"] = []
        affected["affected_area_km2"] = []
        affected["affected_ratio_pct"] = []

    rename_map = {}
    if district_col and district_col in affected.columns:
        rename_map[district_col] = "kecamatan"
    if regency_col and regency_col in affected.columns:
        rename_map[regency_col] = "kab_kota"
    if rename_map:
        affected = affected.rename(columns=rename_map)

    return affected


def save_affected_districts(
    affected_gdf: gpd.GeoDataFrame,
    json_out_path: str = "output/kecamatan_terdampak.json",
    geojson_out_path: str = "output/kecamatan_terdampak.geojson",
) -> None:
    Path(json_out_path).parent.mkdir(parents=True, exist_ok=True)

    df_out = affected_gdf.drop(columns=["geometry"], errors="ignore").copy()
    for col in df_out.columns:
        if pd.api.types.is_datetime64_any_dtype(df_out[col]):
            df_out[col] = df_out[col].dt.strftime("%Y-%m-%d")
        else:
            # Antisipasi jika ada objek Timestamp atau date di dalam kolom bertipe object
            df_out[col] = df_out[col].apply(
                lambda v: v.isoformat() if hasattr(v, "isoformat") else v
            )

    records = df_out.to_dict(orient="records")
    Path(json_out_path).write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    affected_gdf.to_file(geojson_out_path, driver="GeoJSON")


if __name__ == "__main__":
    sample_plume = {
        "type": "Polygon",
        "coordinates": [[
            [112.922, -8.108],
            [113.250, -7.850],
            [113.380, -7.950],
            [113.050, -8.220],
            [112.922, -8.108],
        ]],
    }

    gdf = load_district_boundaries("data/raw/batas_kecamatan_jatim.geojson")
    affected_raw = detect_affected_districts(
        districts_gdf=gdf,
        ash_polygon_geojson=sample_plume,
        district_col="kecamatan",
        regency_col="kab_kota",
    )

    kec_summary = (
        affected_raw.groupby(["kab_kota", "kecamatan"], as_index=False)
        .agg(
            jumlah_unit_poligon=("kecamatan", "count"),
            luas_wilayah_km2=("district_area_km2", "sum"),
            luas_terdampak_km2=("affected_area_km2", "sum"),
        )
    )
    kec_summary["rasio_terdampak_pct"] = (
        (kec_summary["luas_terdampak_km2"] / kec_summary["luas_wilayah_km2"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    kec_summary["luas_wilayah_km2"] = kec_summary["luas_wilayah_km2"].round(2)
    kec_summary["luas_terdampak_km2"] = kec_summary["luas_terdampak_km2"].round(2)

    print("Total kecamatan unik terdampak:", len(kec_summary))
    print(kec_summary.head(15))

    save_affected_districts(
        affected_raw,
        json_out_path="output/kecamatan_terdampak.json",
        geojson_out_path="output/kecamatan_terdampak.geojson",
    )