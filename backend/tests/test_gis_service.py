import json
from pathlib import Path

import pytest

from backend.schemas.gis import AshImpactRequest
from backend.services.gis import (
    GISDatasetNotFoundError,
    GISService,
    GISValidationError,
    gis_service,
)


def _write_temp_datasets(tmp_path: Path, include_districts: bool = True) -> Path:
    raw_dir = tmp_path / "data" / "raw"
    raw_dir.mkdir(parents=True)

    airports = [
        {
            "ident": "WARA",
            "iata_code": "MLG",
            "name": "Abdul Rachman Saleh Airport",
            "municipality": "Malang",
            "latitude": -7.926,
            "longitude": 112.714,
        }
    ]
    (raw_dir / "bandara_jatim.json").write_text(json.dumps(airports), encoding="utf-8")

    boundaries = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"NAME_1": "Jawa Timur", "NAME_2": "Malang", "TYPE_2": "Kabupaten"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[112.5, -8.1], [112.9, -8.1], [112.9, -7.8], [112.5, -7.8], [112.5, -8.1]]],
                },
            }
        ],
    }
    (raw_dir / "jatim.geojson").write_text(json.dumps(boundaries), encoding="utf-8")

    if include_districts:
        districts = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"kecamatan": "Pakis", "kab_kota": "Kabupaten Malang"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [[112.68, -7.96], [112.75, -7.96], [112.75, -7.90], [112.68, -7.90], [112.68, -7.96]]
                        ],
                    },
                }
            ],
        }
        (raw_dir / "batas_kecamatan_jatim.geojson").write_text(json.dumps(districts), encoding="utf-8")

    return tmp_path


def test_gis_service_importable_and_status() -> None:
    status = gis_service.get_status()
    assert status.engine_importable is True
    assert all(status.dependencies.values())


def test_gis_service_missing_dataset_raises_error(tmp_path: Path) -> None:
    svc = GISService(project_root=tmp_path)
    req = AshImpactRequest(
        ash_polygon_geojson={
            "type": "Polygon",
            "coordinates": [[[112.68, -7.96], [112.75, -7.96], [112.75, -7.90], [112.68, -7.90], [112.68, -7.96]]],
        }
    )
    with pytest.raises(GISDatasetNotFoundError):
        svc._run_sync(req)


def test_gis_service_runs_with_temp_datasets_and_validates_geojson(tmp_path: Path) -> None:
    root = _write_temp_datasets(tmp_path, include_districts=True)
    svc = GISService(project_root=root)

    req = AshImpactRequest(
        ash_polygon_geojson={
            "type": "Polygon",
            "coordinates": [[[112.68, -7.96], [112.75, -7.96], [112.75, -7.90], [112.68, -7.90], [112.68, -7.96]]],
        },
        source_coord_lon_lat=[112.714, -7.926],
        include_districts=True,
    )
    res = svc._run_sync(req)

    assert res.ash_geometry_type == "Polygon"
    assert len(res.airports) == 1
    assert res.airports[0]["in_ash_polygon"] is True
    assert len(res.districts_summary) == 1
    assert res.districts_geojson["type"] == "FeatureCollection"
    assert len(res.districts_geojson["features"]) == 1


def test_gis_service_invalid_geojson_raises_validation_error(tmp_path: Path) -> None:
    root = _write_temp_datasets(tmp_path, include_districts=False)
    svc = GISService(project_root=root)

    req = AshImpactRequest(
        ash_polygon_geojson={"type": "Point", "coordinates": [112.7, -7.9]},
        include_districts=False,
    )
    with pytest.raises(GISValidationError):
        svc._run_sync(req)
