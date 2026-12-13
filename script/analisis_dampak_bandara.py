import json
from pathlib import Path
import geopandas as gpd
import pandas as pd
import folium
from shapely.geometry import Point, shape
from shapely.geometry import mapping
from shapely.geometry.base import BaseGeometry
from shapely.validation import make_valid


def validate_and_prepare_ash_input(
    ash_polygon_geojson: dict | None,
    source_coord_lon_lat: list[float] | tuple[float, float] | None = None,
) -> tuple[BaseGeometry, list[float]]:
    """
    Memvalidasi poligon sebaran abu GeoJSON dari BE dan mengembalikan:
    (ash_geom_4326, [source_lon, source_lat]).
    """
    if not ash_polygon_geojson or not isinstance(ash_polygon_geojson, dict):
        raise ValueError("ash_polygon_geojson dari BE kosong atau bukan dictionary GeoJSON yang valid.")

    geom_type = ash_polygon_geojson.get("type")
    if geom_type not in {"Polygon", "MultiPolygon"}:
        raise ValueError(f"Tipe geometri poligon abu tidak didukung: {geom_type}. Harus Polygon atau MultiPolygon.")

    try:
        ash_geom = shape(ash_polygon_geojson)
    except Exception as exc:
        raise ValueError(f"Gagal membentuk geometri dari ash_polygon_geojson: {exc}") from exc

    if ash_geom.is_empty:
        raise ValueError("Geometri poligon abu kosong (empty).")

    if not ash_geom.is_valid:
        ash_geom = make_valid(ash_geom)

    if ash_geom.is_empty:
        raise ValueError("Geometri poligon abu tetap kosong setelah make_valid().")

    # Validasi koordinat sumber [lon, lat]; jika tidak ada, pakai centroid poligon
    if (
        source_coord_lon_lat is not None
        and len(source_coord_lon_lat) == 2
        and all(isinstance(v, (int, float)) for v in source_coord_lon_lat)
    ):
        src_lon = float(source_coord_lon_lat[0])
        src_lat = float(source_coord_lon_lat[1])
        if not (-180.0 <= src_lon <= 180.0 and -90.0 <= src_lat <= 90.0):
            raise ValueError(f"Koordinat sumber di luar rentang lon/lat valid: {[src_lon, src_lat]}")
        source_lon_lat = [src_lon, src_lat]
    else:
        centroid = ash_geom.centroid
        source_lon_lat = [round(float(centroid.x), 6), round(float(centroid.y), 6)]

    return ash_geom, source_lon_lat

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


def summarize_affected_districts(affected_raw: gpd.GeoDataFrame) -> list[dict]:
    if affected_raw is None or affected_raw.empty:
        return []

    summary = (
        affected_raw.groupby(["kab_kota", "kecamatan"], as_index=False)
        .agg(
            jumlah_unit_poligon=("kecamatan", "count"),
            luas_wilayah_km2=("district_area_km2", "sum"),
            luas_terdampak_km2=("affected_area_km2", "sum"),
        )
    )
    summary["rasio_terdampak_pct"] = (
        (summary["luas_terdampak_km2"] / summary["luas_wilayah_km2"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    summary["luas_wilayah_km2"] = summary["luas_wilayah_km2"].round(2)
    summary["luas_terdampak_km2"] = summary["luas_terdampak_km2"].round(2)

    return summary.sort_values(by=["rasio_terdampak_pct", "luas_terdampak_km2"], ascending=False).to_dict(
        orient="records"
    )


def load_airports(json_path: str) -> gpd.GeoDataFrame:
    raw = json.loads(Path(json_path).read_text(encoding="utf-8"))
    # Mendukung format list langsung maupun dict berisi key "airports"
    items = raw if isinstance(raw, list) else raw.get("airports", [])

    records = []
    geometries = []
    for item in items:
        lat = item.get("latitude")
        lon = item.get("longitude")
        if lat is None or lon is None:
            continue
        records.append({
            "ident": item.get("ident"),
            "iata_code": item.get("iata_code"),
            "name": item.get("name"),
            "municipality": item.get("municipality"),
            "latitude": float(lat),
            "longitude": float(lon),
        })
        geometries.append(Point(float(lon), float(lat)))

    return gpd.GeoDataFrame(records, geometry=geometries, crs="EPSG:4326")


def load_boundaries(geojson_path: str) -> gpd.GeoDataFrame:
    gdf = gpd.read_file(geojson_path)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    else:
        gdf = gdf.to_crs("EPSG:4326")
    return gdf


def analyze_ash_plume_impact(
    airports_gdf: gpd.GeoDataFrame,
    ash_polygon_geojson: dict,
    source_coord_lon_lat: tuple[float, float] | None = None,
    metric_crs: str = "EPSG:32749",
) -> gpd.GeoDataFrame:
    ash_geom = shape(ash_polygon_geojson)
    ash_gdf = gpd.GeoDataFrame([{"zone": "ash_plume"}], geometry=[ash_geom], crs="EPSG:4326")

    # Hitung jarak dalam km pada CRS metrik (EPSG:32749 = UTM Zone 49S, cocok untuk Jawa Timur)
    airports_metric = airports_gdf.to_crs(metric_crs).copy()
    ash_metric = ash_gdf.to_crs(metric_crs).geometry.iloc[0]

    result = airports_gdf.copy()
    result["in_ash_polygon"] = airports_gdf.geometry.apply(lambda pt: bool(ash_geom.contains(pt) or ash_geom.intersects(pt)))
    result["distance_to_plume_km"] = airports_metric.geometry.apply(lambda pt: round(pt.distance(ash_metric) / 1000.0, 2))

    if source_coord_lon_lat is not None:
        src_pt = gpd.GeoSeries([Point(*source_coord_lon_lat)], crs="EPSG:4326").to_crs(metric_crs).iloc[0]
        result["distance_to_source_km"] = airports_metric.geometry.apply(lambda pt: round(pt.distance(src_pt) / 1000.0, 2))

    return result


def attach_region(
    airports_gdf: gpd.GeoDataFrame,
    boundaries_gdf: gpd.GeoDataFrame,
    region_cols: list[str] | None = None,
) -> gpd.GeoDataFrame:
    boundaries_4326 = boundaries_gdf.to_crs("EPSG:4326")
    if region_cols:
        available_cols = [c for c in region_cols if c in boundaries_4326.columns]
        boundaries_4326 = boundaries_4326[available_cols + ["geometry"]]

    joined = gpd.sjoin(
        airports_gdf,
        boundaries_4326,
        how="left",
        predicate="intersects",
    )
    joined = joined[~joined.index.duplicated(keep="first")].drop(columns=["index_right"], errors="ignore")
    return joined


def save_impact_results(
    impact_gdf: gpd.GeoDataFrame,
    json_out_path: str = "output/dampak_bandara.json",
    geojson_out_path: str = "output/dampak_bandara.geojson",
) -> None:
    Path(json_out_path).parent.mkdir(parents=True, exist_ok=True)

    # Simpan ringkasan atribut ke JSON (tanpa kolom geometry)
    records = impact_gdf.drop(columns=["geometry"], errors="ignore").to_dict(orient="records")
    Path(json_out_path).write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    # Simpan fitur spasial lengkap ke GeoJSON untuk kebutuhan peta/GIS
    impact_gdf.to_file(geojson_out_path, driver="GeoJSON")

# bagian pembuatan peta
def save_interactive_map(
    impact_gdf: gpd.GeoDataFrame,
    boundaries_gdf: gpd.GeoDataFrame,
    ash_polygon_geojson: dict,
    out_html: str = "output/peta_dampak_bandara.html",
) -> None:
    m = folium.Map(location=[-7.8, 112.7], zoom_start=8, tiles="OpenStreetMap")

    folium.GeoJson(
        boundaries_gdf.to_crs("EPSG:4326").__geo_interface__,
        name="Batas Wilayah Jatim",
        style_function=lambda _: {"color": "#64748b", "weight": 1, "fillOpacity": 0.05},
    ).add_to(m)

    folium.GeoJson(
        {"type": "Feature", "geometry": ash_polygon_geojson, "properties": {"name": "Sebaran Abu"}},
        name="Poligon Sebaran Abu",
        style_function=lambda _: {"color": "#dc2626", "weight": 2, "fillColor": "#ef4444", "fillOpacity": 0.35},
    ).add_to(m)

    for _, row in impact_gdf.iterrows():
        terdampak = bool(row.get("in_ash_polygon"))
        popup_html = (
            f"<b>{row.get('name')}</b> ({row.get('ident')})<br>"
            f"Terdampak Poligon: <b>{terdampak}</b><br>"
            f"Jarak ke Plume: {row.get('distance_to_plume_km')} km<br>"
            f"Jarak ke Sumber: {row.get('distance_to_source_km')} km"
        )
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=7 if terdampak else 5,
            color="#991b1b" if terdampak else "#1d4ed8",
            fill=True,
            fill_color="#ef4444" if terdampak else "#3b82f6",
            fill_opacity=0.85,
            popup=folium.Popup(popup_html, max_width=250),
        ).add_to(m)

    folium.LayerControl().add_to(m)
    Path(out_html).parent.mkdir(parents=True, exist_ok=True)
    m.save(out_html)

def run_ash_impact_analysis(
    ash_polygon_geojson: dict,
    source_coord_lon_lat: list[float] | tuple[float, float] | None = None,
    airports_json_path: str = "data/raw/bandara_jatim.json",
    boundaries_geojson_path: str = "data/raw/jatim.geojson",
    district_geojson_path: str | None = "data/raw/batas_kecamatan_jatim.geojson",
    region_cols: list[str] | None = None,
    metric_crs: str = "EPSG:32749",
) -> dict:
    """
    Entry point utama untuk memproses poligon abu dari BE dan mengembalikan
    hasil analisis dampak bandara + wilayah administratif + kecamatan.
    """
    ash_geom, resolved_source = validate_and_prepare_ash_input(
        ash_polygon_geojson=ash_polygon_geojson,
        source_coord_lon_lat=source_coord_lon_lat,
    )
    cleaned_plume_geojson = mapping(ash_geom)

    # 1. Analisis dampak 12 bandara Jawa Timur
    airports_gdf = load_airports(airports_json_path)
    airports_impact_gdf = analyze_ash_plume_impact(
        airports_gdf=airports_gdf,
        ash_polygon_geojson=cleaned_plume_geojson,
        source_coord_lon_lat=tuple(resolved_source),
        metric_crs=metric_crs,
    )

    if boundaries_geojson_path:
        boundaries_gdf = load_boundaries(boundaries_geojson_path)
        cols = region_cols if region_cols is not None else ["NAME_1", "NAME_2", "TYPE_2"]
        airports_impact_gdf = attach_region(airports_impact_gdf, boundaries_gdf, region_cols=cols)

    df_airports = airports_impact_gdf.drop(columns=["geometry"], errors="ignore").copy()
    for col in df_airports.columns:
        if hasattr(df_airports[col], "dt"):
            df_airports[col] = df_airports[col].dt.strftime("%Y-%m-%d")
    airports_records = df_airports.to_dict(orient="records")

    # 2. Analisis dampak level kecamatan
    affected_raw_gdf = gpd.GeoDataFrame()
    district_summary = []
    if district_geojson_path:
        districts_gdf = load_district_boundaries(district_geojson_path)
        affected_raw_gdf = detect_affected_districts(
            districts_gdf=districts_gdf,
            ash_polygon_geojson=cleaned_plume_geojson,
            district_col="kecamatan",
            regency_col="kab_kota",
            metric_crs=metric_crs,
        )
        district_summary = summarize_affected_districts(affected_raw_gdf)

    return {
        "source_coord_lon_lat": resolved_source,
        "ash_geometry_type": ash_geom.geom_type,
        "ash_polygon_geojson": cleaned_plume_geojson,
        "airports": {
            "gdf": airports_impact_gdf,
            "records": airports_records,
        },
        "districts": {
            "raw_gdf": affected_raw_gdf,
            "summary_records": district_summary,
        },
    }


if __name__ == "__main__":
    airports = load_airports("data/raw/bandara_jatim.json")
    boundaries = load_boundaries("data/raw/jatim.geojson")

# Uji 2: geser poligon simulasi agar menutupi sekitar Abdul Rachman Saleh Airport (Malang)/ koordinat ni nanti akan disesuian dengan data koordinat gn yang sedang erupsi
    sample_plume_uji_2 = {
        "type": "Polygon",
        "coordinates": [[
            [112.68, -7.96],
            [112.75, -7.96],
            [112.75, -7.90],
            [112.68, -7.90],
            [112.68, -7.96],
        ]],
    }

    impact = analyze_ash_plume_impact(
        airports_gdf=airports,
        ash_polygon_geojson=sample_plume_uji_2,
        source_coord_lon_lat=(112.714, -7.926),
    )

    impact = attach_region(impact, boundaries, region_cols=["NAME_1", "NAME_2", "TYPE_2"])
    
    print(impact[["ident", "iata_code", "name", "in_ash_polygon", "distance_to_plume_km", "distance_to_source_km"]])
    print("Kolom setelah join wilayah:", list(impact.columns))

    save_impact_results(impact)
    save_interactive_map(impact, boundaries, sample_plume_uji_2)
    print("Berhasil menyimpan peta ke output/peta_dampak_bandara.html")

