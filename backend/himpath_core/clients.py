"""Live weather and routing clients using free Open-Meteo and OSRM endpoints."""

from datetime import datetime, timezone

import httpx

from himpath_core.models import CorridorPreset, Waypoint, WeatherSample
from himpath_core.physics import haversine_meters

OSRM_BASE = "https://router.project-osrm.org/route/v1/driving"
OPEN_METEO_FORECAST = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ELEVATION = "https://api.open-meteo.com/v1/elevation"


def _sample_points_evenly(
    coords: list[tuple[float, float]], target_count: int = 7
) -> list[tuple[float, float]]:
    if len(coords) <= target_count:
        return coords
    step = (len(coords) - 1) / (target_count - 1)
    return [coords[round(i * step)] for i in range(target_count)]


def _attach_km_markers(raw_points: list[tuple[float, float, float]]) -> list[Waypoint]:
    waypoints: list[Waypoint] = []
    cum_km = 0.0
    prev_lat, prev_lon = raw_points[0][0], raw_points[0][1]
    for idx, (lat, lon, elev) in enumerate(raw_points):
        if idx > 0:
            cum_km += haversine_meters(prev_lat, prev_lon, lat, lon) / 1000.0
        waypoints.append(
            Waypoint(lat=lat, lon=lon, elevation_m=elev, km_marker=round(cum_km, 2))
        )
        prev_lat, prev_lon = lat, lon
    return waypoints


def fetch_corridor_waypoints(
    preset: CorridorPreset, target_count: int = 7
) -> tuple[list[Waypoint], bool]:
    """Fetch road geometry from OSRM and elevations from Open-Meteo.

    Falls back cleanly to curated corridor points if the public API is slow or unreachable.
    Returns (waypoints, used_live_geometry).
    """
    try:
        url = (
            f"{OSRM_BASE}/{preset.start_lon},{preset.start_lat};"
            f"{preset.end_lon},{preset.end_lat}"
        )
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(url, params={"overview": "simplified", "geometries": "geojson"})
            resp.raise_for_status()
            routes = resp.json().get("routes", [])
            if not routes:
                raise ValueError("OSRM returned no routes")
            # GeoJSON coordinates come as [lon, lat].
            lon_lat = routes[0]["geometry"]["coordinates"]
            sampled = _sample_points_evenly([(lat, lon) for lon, lat in lon_lat], target_count)

            elev_resp = client.get(
                OPEN_METEO_ELEVATION,
                params={
                    "latitude": ",".join(f"{lat:.4f}" for lat, _ in sampled),
                    "longitude": ",".join(f"{lon:.4f}" for _, lon in sampled),
                },
            )
            elev_resp.raise_for_status()
            elevations = elev_resp.json().get("elevation", [])
            if len(elevations) != len(sampled):
                raise ValueError("Elevation array length mismatch")

            merged = [(lat, lon, float(elev)) for (lat, lon), elev in zip(sampled, elevations)]
            return _attach_km_markers(merged), True
    except Exception:
        return _attach_km_markers(preset.fallback_points), False


def _pick_hour_index(hourly_times: list[str], target_hour_offset: int) -> int:
    if not hourly_times:
        return 0
    now_utc = datetime.now(timezone.utc)
    # Open-Meteo returns ISO timestamps in GMT when timezone=UTC.
    best_idx = 0
    best_diff = float("inf")
    for idx, ts in enumerate(hourly_times):
        dt = datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
        diff = abs((dt - now_utc).total_seconds())
        if diff < best_diff:
            best_diff = diff
            best_idx = idx
    return min(len(hourly_times) - 1, max(0, best_idx + target_hour_offset))


def fetch_weather_samples(
    waypoints: list[Waypoint],
    hour_offset: int = 0,
    scenario: str = "live",
) -> tuple[list[WeatherSample], str]:
    """Fetch hourly weather from Open-Meteo for each waypoint.

    Supports scenario='sunset_freeze' or 'dense_fog' so demos can showcase
    critical winter edge cases reliably on demand without waiting for 5 PM.
    """
    if scenario == "sunset_freeze":
        return _build_sunset_freeze_samples(waypoints), "simulated_sunset_freeze"
    if scenario == "dense_fog":
        return _build_dense_fog_samples(waypoints), "simulated_dense_fog"

    try:
        with httpx.Client(timeout=6.0) as client:
            resp = client.get(
                OPEN_METEO_FORECAST,
                params={
                    "latitude": ",".join(f"{wp.lat:.4f}" for wp in waypoints),
                    "longitude": ",".join(f"{wp.lon:.4f}" for wp in waypoints),
                    "hourly": (
                        "temperature_2m,dew_point_2m,precipitation,snowfall,"
                        "visibility,shortwave_radiation,wind_speed_10m"
                    ),
                    "forecast_days": 2,
                    "timezone": "UTC",
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            # Open-Meteo returns a single dict if 1 point, or a list of dicts for multiple points.
            items = payload if isinstance(payload, list) else [payload]
            if len(items) != len(waypoints):
                raise ValueError("Unexpected Open-Meteo response length")

            samples: list[WeatherSample] = []
            for item in items:
                hourly = item["hourly"]
                idx = _pick_hour_index(hourly["time"], hour_offset)
                prev_idx = max(0, idx - 1)
                samples.append(
                    WeatherSample(
                        temp_c=float(hourly["temperature_2m"][idx]),
                        dew_point_c=float(hourly["dew_point_2m"][idx]),
                        precipitation_mm=float(hourly["precipitation"][idx]),
                        snowfall_cm=float(hourly["snowfall"][idx]),
                        visibility_m=float(hourly["visibility"][idx]),
                        shortwave_radiation_wm2=float(hourly["shortwave_radiation"][idx]),
                        wind_speed_kmh=float(hourly["wind_speed_10m"][idx]),
                        prior_hour_temp_c=float(hourly["temperature_2m"][prev_idx]),
                        prior_hour_precip_mm=float(hourly["precipitation"][prev_idx]),
                        grid_elevation_m=float(item.get("elevation", 0.0)),
                    )
                )
            return samples, "live"
    except Exception:
        return _build_sunset_freeze_samples(waypoints), "fallback_offline"


def _build_sunset_freeze_samples(waypoints: list[Waypoint]) -> list[WeatherSample]:
    """Realistic late-afternoon freeze-thaw profile used as offline fallback or demo toggle."""
    samples: list[WeatherSample] = []
    for wp in waypoints:
        elev_drop = max(0.0, (wp.elevation_m - 1500.0) / 1000.0) * 6.5
        temp = round(4.8 - elev_drop, 1)
        samples.append(
            WeatherSample(
                temp_c=temp,
                dew_point_c=round(temp - 1.1, 1),
                precipitation_mm=0.2 if wp.elevation_m > 2400 else 0.0,
                snowfall_cm=0.6 if wp.elevation_m > 2950 else 0.0,
                visibility_m=180.0 if wp.elevation_m > 2700 else 950.0,
                shortwave_radiation_wm2=12.0,
                wind_speed_kmh=14.0,
                prior_hour_temp_c=round(temp + 2.2, 1),
                prior_hour_precip_mm=0.4 if wp.elevation_m > 2300 else 0.0,
                grid_elevation_m=wp.elevation_m,
            )
        )
    return samples


def _build_dense_fog_samples(waypoints: list[Waypoint]) -> list[WeatherSample]:
    """Realistic North India winter dawn radiation-fog profile."""
    samples: list[WeatherSample] = []
    for idx, wp in enumerate(waypoints):
        in_fog_pocket = 1 <= idx <= max(1, len(waypoints) - 2)
        samples.append(
            WeatherSample(
                temp_c=5.4 if in_fog_pocket else 7.2,
                dew_point_c=5.1 if in_fog_pocket else 5.8,
                precipitation_mm=0.0,
                snowfall_cm=0.0,
                visibility_m=95.0 if in_fog_pocket else 700.0,
                shortwave_radiation_wm2=15.0,
                wind_speed_kmh=4.0,
                prior_hour_temp_c=6.2,
                prior_hour_precip_mm=0.0,
                grid_elevation_m=wp.elevation_m,
            )
        )
    return samples
