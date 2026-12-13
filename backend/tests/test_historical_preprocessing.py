import math
import sys
from pathlib import Path

import pytest

# Tambahkan direktori scripts studi kasus ke sys.path untuk pengujian deterministik
_SCRIPTS_DIR = (
    Path(__file__).resolve().parents[2]
    / "research"
    / "historical_validation"
    / "semeru_20211204"
    / "scripts"
)
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from parse_vaac import parse_deg_min_coord, parse_vaac_advisory_block  # noqa: E402
from process_era5 import (  # noqa: E402
    geopotential_to_height_m,
    normalize_utc_timestamp,
    uv_to_wind_speed_and_direction,
)


@pytest.mark.parametrize(
    "u,v,exp_speed,exp_dir",
    [
        (10.0, 0.0, 10.0, 270.0),   # bergerak ke timur -> dari barat (270)
        (-10.0, 0.0, 10.0, 90.0),   # bergerak ke barat -> dari timur (90)
        (0.0, 10.0, 10.0, 180.0),   # bergerak ke utara -> dari selatan (180)
        (0.0, -10.0, 10.0, 0.0),    # bergerak ke selatan -> dari utara (0)
        (0.0, 0.0, 0.0, None),      # angin nol -> arah undefined
    ],
)
def test_uv_to_wind_speed_and_direction(
    u: float, v: float, exp_speed: float, exp_dir: float | None
) -> None:
    spd, direction = uv_to_wind_speed_and_direction(u, v)
    assert pytest.approx(spd, abs=1e-6) == exp_speed
    if exp_dir is None:
        assert direction is None
    else:
        assert pytest.approx(direction, abs=1e-6) == exp_dir


def test_geopotential_to_height_and_non_finite() -> None:
    assert pytest.approx(geopotential_to_height_m(9806.65), rel=1e-6) == 1000.0
    with pytest.raises(ValueError):
        uv_to_wind_speed_and_direction(float("nan"), 1.0)
    with pytest.raises(ValueError):
        geopotential_to_height_m(float("inf"))


def test_utc_normalization() -> None:
    assert normalize_utc_timestamp("2021-12-04T13:30:00+07:00") == "2021-12-04T06:30:00+00:00"
    with pytest.raises(ValueError):
        normalize_utc_timestamp("2021-12-04T13:30:00")


def test_parse_deg_min_coord_lon_lat_order() -> None:
    lon, lat = parse_deg_min_coord("S", "08", "09", "E", "113", "03")
    assert math.isclose(lat, -8.15, abs_tol=1e-6)
    assert math.isclose(lon, 113.05, abs_tol=1e-6)


def test_parse_vaac_advisory_fixture_separates_obs_fcst_and_fl() -> None:
    # Fixture parser sintetis (bukan data observasi historis)
    fixture_vaa = """ADVISORY NR: 2021/165
DTG: 20211204/1200Z
VOLCANO: SEMERU 263300
PSN: S0806 E11255
SUMMIT ELEV: 3676M
INFO SOURCE: HIMAWARI-8
ERUPTION DETAILS: ERUPTION AT 04/0747Z
OBS VA DTG: 04/1140Z
OBS VA CLD: FL500 S0806 E11255 - S0830 E11220 - S0815 E11210 - S0806 E11255 FL300 S0806 E11255 - S0806 E11220 - S0800 E11230 - S0806 E11255
FCST VA CLD +6 HR: 04/1740Z FL500 S0810 E11240 - S0840 E11200 - S0820 E11150 - S0810 E11240
FCST VA CLD +12 HR: 04/2340Z NO VA EXP
FCST VA CLD +18 HR: 05/0540Z NO VA EXP
RMK: TEST FIXTURE
"""
    parsed = parse_vaac_advisory_block(fixture_vaa, source_url="fixture://vaac")
    assert parsed["advisory_number"] == "2021/165"
    assert len(parsed["obs_layers"]) == 2
    assert [l["flight_level"] for l in parsed["obs_layers"]] == ["FL500", "FL300"]
    assert len(parsed["fcst_layers"]["+6h"]) == 1
    assert parsed["fcst_layers"]["+6h"][0]["flight_level"] == "FL500"
    # Pastikan ring tertutup dan urutan [lon, lat]
    ring = parsed["obs_layers"][0]["coordinates"][0]
    assert ring[0] == ring[-1]
    assert ring[0][0] > 100.0 and ring[0][1] < 0.0
