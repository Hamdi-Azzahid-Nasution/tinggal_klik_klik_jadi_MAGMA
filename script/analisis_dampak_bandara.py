import json
from pathlib import Path
import geopandas as gpd
from shapely.geometry import Point, shape
import folium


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

