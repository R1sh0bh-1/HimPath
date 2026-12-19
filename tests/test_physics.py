from himpath_core.models import RiskLevel, Waypoint, WeatherSample
from himpath_core.physics import (
    adjust_temp_for_elevation,
    assess_corridor,
    assess_segment,
    compute_black_ice_score,
    haversine_meters,
)


def test_elevation_lapse_rate_cools_high_passes():
    # Valley grid says 6 C at 1,500m, road climbs to 3,100m (1,600m higher -> ~10.4 C cooler).
    adjusted = adjust_temp_for_elevation(
        temp_c=6.0,
        point_elevation_m=3100.0,
        grid_elevation_m=1500.0,
    )
    assert adjusted < -3.5
    assert adjusted > -5.0


def test_sunset_freeze_thaw_triggers_red_black_ice():
    wp = Waypoint(lat=32.37, lon=77.14, elevation_m=3060.0, km_marker=24.5)
    # Afternoon was +2.0 C with light precip, now cooling to -0.5 C after sunset.
    sample = WeatherSample(
        temp_c=-0.5,
        dew_point_c=-1.2,
        precipitation_mm=0.2,
        snowfall_cm=0.0,
        visibility_m=900.0,
        shortwave_radiation_wm2=8.0,
        wind_speed_kmh=12.0,
        prior_hour_temp_c=2.0,
        prior_hour_precip_mm=0.4,
        grid_elevation_m=3060.0,
    )
    score = compute_black_ice_score(-0.5, sample, wp.elevation_m)
    seg = assess_segment(0, wp, sample)
    assert score >= 0.68
    assert seg.risk_level == RiskLevel.RED
    assert "Black Ice" in seg.primary_hazard


def test_plains_dense_fog_under_150m_triggers_red():
    wp = Waypoint(lat=28.04, lon=77.64, elevation_m=192.0, km_marker=55.0)
    sample = WeatherSample(
        temp_c=5.2,
        dew_point_c=5.0,
        precipitation_mm=0.0,
        snowfall_cm=0.0,
        visibility_m=90.0,
        shortwave_radiation_wm2=12.0,
        wind_speed_kmh=3.0,
        grid_elevation_m=192.0,
    )
    seg = assess_segment(1, wp, sample)
    assert seg.risk_level == RiskLevel.RED
    assert seg.fog_risk_score >= 0.9
    assert "Fog" in seg.primary_hazard


def test_clear_midday_conditions_return_green():
    wp = Waypoint(lat=31.10, lon=77.17, elevation_m=2150.0, km_marker=0.0)
    sample = WeatherSample(
        temp_c=11.0,
        dew_point_c=2.0,
        precipitation_mm=0.0,
        snowfall_cm=0.0,
        visibility_m=10000.0,
        shortwave_radiation_wm2=450.0,
        wind_speed_kmh=8.0,
        grid_elevation_m=2150.0,
    )
    seg = assess_segment(0, wp, sample)
    assert seg.risk_level == RiskLevel.GREEN
    assert seg.black_ice_score < 0.38


def test_corridor_assessment_generates_english_and_hindi_scripts():
    wps = [
        Waypoint(lat=32.24, lon=77.18, elevation_m=1950.0, km_marker=0.0),
        Waypoint(lat=32.37, lon=77.14, elevation_m=3060.0, km_marker=22.0),
    ]
    samples = [
        WeatherSample(
            temp_c=7.0,
            dew_point_c=1.0,
            precipitation_mm=0.0,
            snowfall_cm=0.0,
            visibility_m=8000.0,
            shortwave_radiation_wm2=250.0,
            grid_elevation_m=1950.0,
        ),
        WeatherSample(
            temp_c=-1.0,
            dew_point_c=-1.5,
            precipitation_mm=0.3,
            snowfall_cm=0.8,
            visibility_m=300.0,
            shortwave_radiation_wm2=10.0,
            prior_hour_temp_c=1.8,
            grid_elevation_m=3060.0,
        ),
    ]
    report = assess_corridor("manali-sissu", "Manali -> Atal Tunnel -> Sissu", wps, samples)
    assert report.overall_risk == RiskLevel.RED
    assert report.snow_chains_recommended is True
    assert "Snow chains" in report.voice_script_en
    assert "HimPath chetavani" in report.voice_script_hi


def test_haversine_distance_reasonable():
    # Roughly 1.1 km between two points ~0.01 deg latitude apart.
    dist = haversine_meters(28.50, 77.20, 28.51, 77.20)
    assert 1050.0 < dist < 1150.0
