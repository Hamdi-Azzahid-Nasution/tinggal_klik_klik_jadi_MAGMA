"""Script pengunduh ERA5 hourly pressure levels untuk studi kasus Semeru 4 Desember 2021.

Memerlukan:
- Paket `cdsapi` terpasang di Python environment.
- File kredensial `~/.cdsapirc` yang valid dan persetujuan Terms of Use dataset di Copernicus CDS.
"""

from pathlib import Path
import json


ERA5_REQUEST = {
    "product_type": ["reanalysis"],
    "variable": [
        "u_component_of_wind",
        "v_component_of_wind",
        "geopotential",
    ],
    "year": ["2021"],
    "month": ["12"],
    "day": ["04", "05"],
    "time": [
        "00:00", "01:00", "02:00", "03:00", "04:00", "05:00",
        "06:00", "07:00", "08:00", "09:00", "10:00", "11:00",
        "12:00", "13:00", "14:00", "15:00", "16:00", "17:00",
        "18:00", "19:00", "20:00", "21:00", "22:00", "23:00",
    ],
    "pressure_level": ["850", "700", "500", "300", "250", "200", "150", "100"],
    "data_format": "netcdf",
    "download_format": "unarchived",
    # Area [North, West, South, East] mencakup grid 0.25 deg 3x3 di sekitar Semeru (-8.100, 112.917)
    "area": [-7.75, 112.5, -8.5, 113.25],
}


def main() -> None:
    case_dir = Path(__file__).resolve().parents[1]
    meta_path = case_dir / "metadata" / "era5_request.json"
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(ERA5_REQUEST, indent=2), encoding="utf-8")

    try:
        import cdsapi  # type: ignore[import-not-found]
    except ImportError as exc:
        raise SystemExit(
            "BLOCKED_CDS_CREDENTIALS_REQUIRED: paket 'cdsapi' belum terpasang "
            "dan ~/.cdsapirc diperlukan untuk mengunduh ERA5."
        ) from exc

    out_file = case_dir / "raw" / "era5" / "semeru_20211204_era5_pressure_levels.nc"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    client = cdsapi.Client()
    client.retrieve("reanalysis-era5-pressure-levels", ERA5_REQUEST, str(out_file))
    print(f"Downloaded ERA5 to {out_file}")


if __name__ == "__main__":
    main()
