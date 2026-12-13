"""Parser VAAC Darwin Volcanic Ash Advisory & GDACS archive untuk studi kasus Semeru 2021-12-04."""

import json
import re
from pathlib import Path
from typing import Any

_COORD_PAIR_RE = re.compile(r"\b([NS])(\d{2})(\d{2})\s+([EW])(\d{3})(\d{2})\b")


def parse_deg_min_coord(lat_hem: str, lat_deg: str, lat_min: str, lon_hem: str, lon_deg: str, lon_min: str) -> list[float]:
    """Mengonversi koordinat derajat-menit VAAC (mis. S0809 E11303) ke [longitude, latitude] EPSG:4326."""
    lat = int(lat_deg) + int(lat_min) / 60.0
    if lat_hem.upper() == "S":
        lat = -lat
    lon = int(lon_deg) + int(lon_min) / 60.0
    if lon_hem.upper() == "W":
        lon = -lon
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise ValueError(f"Parsed coordinates out of range: lon={lon}, lat={lat}")
    return [round(lon, 6), round(lat, 6)]


def extract_polygon_coords_from_text(text: str) -> list[list[float]]:
    """Mengekstrak daftar titik [lon, lat] dari teks koordinat VAAC dan menutup ring jika perlu."""
    pts: list[list[float]] = []
    for m in _COORD_PAIR_RE.finditer(text):
        pts.append(parse_deg_min_coord(*m.groups()))
    if len(pts) >= 3 and pts[0] != pts[-1]:
        pts.append(pts[0])
    return pts


def parse_vaac_advisory_block(raw_text: str, source_url: str = "") -> dict[str, Any]:
    """Mem-parse satu blok teks VAA standar (memisahkan OBS VA CLD dan FCST VA CLD serta per FL)."""
    def _field(name: str) -> str | None:
        m = re.search(rf"^{re.escape(name)}:\s*(.+?)(?=\n[A-Z0-9 +/]+:|\Z)", raw_text, flags=re.MULTILINE | re.DOTALL)
        return " ".join(m.group(1).split()) if m else None

    advisory_nr = _field("ADVISORY NR")
    dtg = _field("DTG")
    obs_dtg = _field("OBS VA DTG")
    obs_cld = _field("OBS VA CLD") or ""
    fcst_6 = _field("FCST VA CLD +6 HR") or ""
    fcst_12 = _field("FCST VA CLD +12 HR") or ""
    fcst_18 = _field("FCST VA CLD +18 HR") or ""

    def _split_by_fl(section_text: str) -> list[dict[str, Any]]:
        layers: list[dict[str, Any]] = []
        # Pisahkan berdasarkan pola FLxxx/FLyyy atau SFC/FLxxx
        chunks = re.split(r"(?=(?:SFC/)?FL\d{3}\b)", section_text)
        for ch in chunks:
            fl_m = re.search(r"\b((?:SFC/)?FL\d{3})\b", ch)
            if not fl_m:
                continue
            fl = fl_m.group(1)
            ring = extract_polygon_coords_from_text(ch)
            if len(ring) >= 4:
                layers.append(
                    {
                        "flight_level": fl,
                        "coordinates": [ring],
                        "raw_segment": ch.strip(),
                    }
                )
        return layers

    return {
        "advisory_number": advisory_nr,
        "dtg": dtg,
        "volcano": _field("VOLCANO"),
        "psn": _field("PSN"),
        "summit_elev": _field("SUMMIT ELEV"),
        "info_source": _field("INFO SOURCE"),
        "eruption_details": _field("ERUPTION DETAILS"),
        "obs_va_dtg": obs_dtg,
        "obs_layers": _split_by_fl(obs_cld),
        "fcst_layers": {
            "+6h": _split_by_fl(fcst_6),
            "+12h": _split_by_fl(fcst_12),
            "+18h": _split_by_fl(fcst_18),
        },
        "remarks": _field("RMK"),
        "source_url": source_url,
    }


def extract_gdacs_summary_entries(html_path: Path) -> list[dict[str, str]]:
    """Mengekstrak ringkasan advisory dari HTML GDACS (https://gdacs.org/gts.aspx?eventid=1000035&eventtype=VO)."""
    raw = html_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r'<div id="(gts_2021-1[67]\d)"[^>]*>.*?Volcanic Ash Advisory issued on (\d{4}-\d{2}-\d{2} at \d{2}:\d{2} UTC)\..*?<table[^>]*>(.*?)</table>',
        flags=re.DOTALL | re.IGNORECASE,
    )
    entries: list[dict[str, str]] = []
    for m in pattern.finditer(raw):
        adv_id = m.group(1).replace("gts_", "").replace("-", "/")
        issued_utc = m.group(2)
        summary_text = " ".join(re.sub(r"<[^>]+>", " ", m.group(3)).split())
        entries.append(
            {
                "advisory_number": adv_id,
                "issued_utc": issued_utc,
                "summary_text": summary_text,
            }
        )
    return entries


if __name__ == "__main__":
    case_dir = Path(__file__).resolve().parents[1]
    gdacs_html = case_dir / "raw" / "vaac" / "gdacs_1000035_vo.html"
    if gdacs_html.is_file():
        items = extract_gdacs_summary_entries(gdacs_html)
        out_json = case_dir / "processed" / "gdacs_advisory_summaries.json"
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(items, indent=2), encoding="utf-8")
        print(f"Extracted {len(items)} GDACS advisory summaries (2021/16x-17x) to {out_json}")
