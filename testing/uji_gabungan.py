from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from script.analisis_dampak_bandara import run_ash_impact_analysis


def main() -> None:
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

    result = run_ash_impact_analysis(
        ash_polygon_geojson=sample_plume,
        source_coord_lon_lat=[112.922, -8.108],
    )

    print("Sumber:", result["source_coord_lon_lat"])
    print("Tipe geometri:", result["ash_geometry_type"])
    print("Jumlah record bandara:", len(result["airports"]["records"]))
    print("Bandara terdampak:", [a["name"] for a in result["airports"]["records"] if a.get("in_ash_polygon")])
    print("Jumlah kecamatan terdampak:", len(result["districts"]["summary_records"]))
    print("Top 5 kecamatan terdampak:", result["districts"]["summary_records"][:5])


if __name__ == "__main__":
    main()