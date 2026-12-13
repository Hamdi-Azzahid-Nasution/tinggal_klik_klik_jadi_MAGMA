import math
from typing import Any

from pyproj import CRS, Geod, Transformer
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, mapping
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shapely_transform
from shapely.ops import unary_union
from shapely.validation import make_valid

from backend.schemas.plume import PlumeGeometryResult, PlumeProjectionResult
from backend.services.plume.exceptions import PlumeGeometryError, PlumeValidationError

_WGS84_GEOD = Geod(ellps="WGS84")
_WGS84_CRS = CRS.from_epsg(4326)
_ENDPOINT_TOLERANCE_DEG = 1e-5
_TEARDROP_PEAK_T = 0.6
_TEARDROP_STEPS = 24


def _teardrop_half_width_m(t: float, max_half_width_m: float) -> float:
    """Profil lebar setengah tetesan: runcing di sumber (t=0), puncak di t=0.6, membulat di ujung (t=1)."""
    if t <= 0.0 or t >= 1.0:
        return 0.0
    if t <= _TEARDROP_PEAK_T:
        return max_half_width_m * math.sin((math.pi / 2.0) * (t / _TEARDROP_PEAK_T))
    tail_ratio = (t - _TEARDROP_PEAK_T) / (1.0 - _TEARDROP_PEAK_T)
    return max_half_width_m * math.sqrt(max(0.0, 1.0 - tail_ratio * tail_ratio))


def _build_teardrop_corridor_aeqd(line_aeqd: LineString, max_half_width_m: float) -> Polygon | MultiPolygon:
    """Bangun poligon koridor berbentuk tetesan mengikuti lintasan LineString pada CRS metrik AEQD."""
    if line_aeqd.length <= 0.0:
        raise PlumeGeometryError("Cannot build teardrop corridor for zero-length trajectory")

    samples: list[Polygon | Point] = []
    for i in range(_TEARDROP_STEPS + 1):
        t = i / _TEARDROP_STEPS
        pt = line_aeqd.interpolate(t, normalized=True)
        w = _teardrop_half_width_m(t, max_half_width_m)
        samples.append(pt if w <= 1e-6 else pt.buffer(w, quad_segs=16))

    segments = [samples[i - 1].union(samples[i]).convex_hull for i in range(1, len(samples))]
    merged = unary_union(segments)
    return _extract_polygonal_geometry(merged)


def _extract_polygonal_geometry(geom: BaseGeometry) -> Polygon | MultiPolygon:
    """Memastikan geometri hasil buffer/validasi hanya berupa Polygon atau MultiPolygon."""
    if not geom.is_valid:
        geom = make_valid(geom)
    if geom.is_empty:
        raise PlumeGeometryError("Buffered corridor geometry is empty")
    if geom.geom_type in ("Polygon", "MultiPolygon"):
        return geom  # type: ignore[return-value]
    if geom.geom_type == "GeometryCollection":
        polys = [g for g in geom.geoms if g.geom_type in ("Polygon", "MultiPolygon") and not g.is_empty]
        if not polys:
            raise PlumeGeometryError("GeometryCollection contains no polygonal components")
        merged = unary_union(polys)
        if merged.geom_type in ("Polygon", "MultiPolygon"):
            return merged  # type: ignore[return-value]
    raise PlumeGeometryError(f"Unsupported corridor geometry type: {geom.geom_type}")


def build_plume_geometry(
    projection_result: PlumeProjectionResult,
    corridor_half_width_m: float | None = None,
) -> PlumeGeometryResult:
    """Membangun GeoJSON FeatureCollection (Point, LineString, dan opsional Polygon koridor)."""
    if corridor_half_width_m is not None:
        if not math.isfinite(corridor_half_width_m) or corridor_half_width_m <= 0.0:
            raise PlumeValidationError(
                f"corridor_half_width_m must be finite and > 0, got {corridor_half_width_m}"
            )

    src_lat = projection_result.source_coordinates.latitude
    src_lon = projection_result.source_coordinates.longitude

    aeqd_crs = CRS.from_proj4(
        f"+proj=aeqd +lat_0={src_lat} +lon_0={src_lon} +datum=WGS84 +units=m +no_defs"
    )
    to_aeqd = Transformer.from_crs(_WGS84_CRS, aeqd_crs, always_xy=True).transform
    to_wgs84 = Transformer.from_crs(aeqd_crs, _WGS84_CRS, always_xy=True).transform

    features: list[dict[str, Any]] = []
    stationary_horizons: list[int] = []
    corridor_count = 0

    for proj in projection_result.projections:
        base_props = {
            "volcano_code": projection_result.volcano_code,
            "forecast_horizon_hours": proj.forecast_horizon_hours,
            "forecast_timestamp": proj.forecast_timestamp,
            "model_method": projection_result.model_metadata.method,
            "pressure_level_hpa": projection_result.pressure_level_hpa,
            "is_observed_footprint": False,
            "is_dispersion_footprint": False,
        }

        # 1. Point: projected_plume_position
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [proj.projected_longitude, proj.projected_latitude],
                },
                "properties": {
                    **base_props,
                    "geometry_semantics": "projected_plume_position",
                },
            }
        )

        # 2. LineString: plume_trajectory (akumulasi interval dari sumber)
        cum_east = 0.0
        cum_north = 0.0
        coords: list[tuple[float, float]] = [(src_lon, src_lat)]
        vertices_meta: list[dict[str, Any]] = []
        has_movement = False

        for iv in proj.intervals_used:
            cum_east += iv.delta_east_m
            cum_north += iv.delta_north_m
            cum_dist = math.hypot(cum_east, cum_north)
            if cum_dist > 0.0:
                has_movement = True
                raw_bearing = math.degrees(math.atan2(cum_east, cum_north)) % 360.0
                cum_bearing = 0.0 if raw_bearing == 360.0 else raw_bearing
                v_lon, v_lat, _ = _WGS84_GEOD.fwd(src_lon, src_lat, cum_bearing, cum_dist)
            else:
                cum_bearing = None
                v_lon, v_lat = src_lon, src_lat

            coords.append((v_lon, v_lat))
            vertices_meta.append(
                {
                    "timestamp": iv.end_timestamp,
                    "cumulative_east_m": cum_east,
                    "cumulative_north_m": cum_north,
                    "distance_m": cum_dist,
                    "bearing_deg": cum_bearing,
                }
            )

        if not has_movement:
            stationary_horizons.append(proj.forecast_horizon_hours)
            continue

        # Validasi endpoint LineString sesuai dengan projected_longitude/latitude Plume Engine
        last_lon, last_lat = coords[-1]
        if (
            abs(last_lon - proj.projected_longitude) > _ENDPOINT_TOLERANCE_DEG
            or abs(last_lat - proj.projected_latitude) > _ENDPOINT_TOLERANCE_DEG
        ):
            raise PlumeGeometryError(
                f"LineString endpoint ({last_lon}, {last_lat}) does not match "
                f"Plume Engine endpoint ({proj.projected_longitude}, {proj.projected_latitude})"
            )

        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[lon, lat] for lon, lat in coords],
                },
                "properties": {
                    **base_props,
                    "geometry_semantics": "plume_trajectory",
                    "vertices_metadata": vertices_meta,
                },
            }
        )

        # 3. Teardrop Corridor Polygon (hanya jika corridor_half_width_m diberikan)
        if corridor_half_width_m is not None:
            line_wgs84 = LineString(coords)
            line_aeqd = shapely_transform(to_aeqd, line_wgs84)
            valid_aeqd = _build_teardrop_corridor_aeqd(line_aeqd, corridor_half_width_m)
            corridor_wgs84 = _extract_polygonal_geometry(shapely_transform(to_wgs84, valid_aeqd))

            features.append(
                {
                    "type": "Feature",
                    "geometry": mapping(corridor_wgs84),
                    "properties": {
                        **base_props,
                        "geometry_semantics": "operational_trajectory_corridor",
                        "corridor_half_width_m": corridor_half_width_m,
                        "corridor_width_m": 2.0 * corridor_half_width_m,
                        "corridor_shape": "teardrop_tapered",
                        "width_source": "explicit_user_input",
                        "buffer_crs": "local_aeqd_wgs84_meters",
                    },
                }
            )
            corridor_count += 1

    if corridor_half_width_m is None:
        corridor_status = "not_generated_width_not_provided"
    elif corridor_count == 0:
        corridor_status = "not_generated_stationary_plume"
    else:
        corridor_status = "generated"

    return PlumeGeometryResult(
        volcano_code=projection_result.volcano_code,
        corridor_generated=corridor_count > 0,
        corridor_status=corridor_status,
        corridor_half_width_m=corridor_half_width_m,
        corridor_width_m=(2.0 * corridor_half_width_m) if corridor_half_width_m is not None else None,
        stationary_horizons=stationary_horizons,
        feature_collection={
            "type": "FeatureCollection",
            "features": features,
        },
    )
