from himpath_core.clients import fetch_weather_samples
from himpath_core.corridors import get_corridor_preset, list_corridors
from himpath_core.models import RiskLevel, Waypoint
from himpath_core.physics import assess_corridor


def test_corridors_include_both_mountain_and_highway():
    corridors = list_corridors()
    types = {c.corridor_type for c in corridors}
    assert "mountain" in types
    assert "highway" in types
    assert len(corridors) >= 5


def test_simulated_dense_fog_scenario_flags_red():
    preset = get_corridor_preset("yamuna-exp")
    wps = [
        Waypoint(lat=lat, lon=lon, elevation_m=elev, km_marker=float(idx * 25))
        for idx, (lat, lon, elev) in enumerate(preset.fallback_points)
    ]
    samples, mode = fetch_weather_samples(wps, scenario="dense_fog")
    assert mode == "simulated_dense_fog"
    report = assess_corridor(preset.id, preset.name, wps, samples, source_mode=mode)
    assert report.overall_risk == RiskLevel.RED
    assert report.min_visibility_m < 150.0
