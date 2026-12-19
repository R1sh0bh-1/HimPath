"""Deterministic winter road physics: elevation lapse, freeze-thaw black ice, and fog."""

import math

from himpath_core.models import (
    RiskLevel,
    RouteAssessment,
    SegmentRisk,
    Waypoint,
    WeatherSample,
)

# Standard environmental lapse rate: roughly 6.5 C cooler per 1,000 meters climbed.
LAPSE_RATE_C_PER_KM = 6.5


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance between two GPS coordinates in meters."""
    radius_m = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * radius_m * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def adjust_temp_for_elevation(
    temp_c: float,
    point_elevation_m: float,
    grid_elevation_m: float | None,
) -> float:
    """Adjust gridded weather temperature to the road segment's actual elevation.

    Coarse weather grids often report valley temperatures for mountain passes.
    """
    if grid_elevation_m is None:
        return round(temp_c, 2)
    delta_km = (point_elevation_m - grid_elevation_m) / 1000.0
    # Only apply full lapse correction when elevation differs noticeably.
    if abs(delta_km) < 0.05:
        return round(temp_c, 2)
    return round(temp_c - (delta_km * LAPSE_RATE_C_PER_KM), 2)


def compute_black_ice_score(
    adjusted_temp_c: float,
    sample: WeatherSample,
    elevation_m: float,
) -> float:
    """Return a 0.0 to 1.0 black-ice probability score for a road segment.

    Black ice typically forms when surface moisture from afternoon melt or light
    precipitation refreezes as temperature crosses near or below 0 C after sunset.
    """
    score = 0.0

    # Cold surface window: bridges and shaded mountain curves freeze even slightly above 0 C.
    if adjusted_temp_c <= -2.0:
        score += 0.40
    elif adjusted_temp_c <= 0.5:
        score += 0.32
    elif adjusted_temp_c <= 2.0:
        score += 0.16

    # Moisture availability: active snow/rain, recent melt, or high near-surface humidity.
    has_active_moisture = sample.precipitation_mm > 0.05 or sample.snowfall_cm > 0.0
    had_recent_melt = (
        sample.prior_hour_temp_c is not None
        and sample.prior_hour_temp_c > 0.5
        and adjusted_temp_c <= 0.5
    ) or sample.prior_hour_precip_mm > 0.05

    spread_c = adjusted_temp_c - sample.dew_point_c
    if has_active_moisture:
        score += 0.30
    elif had_recent_melt:
        score += 0.25
    elif spread_c <= 1.5 and adjusted_temp_c <= 1.5:
        score += 0.18

    # Low solar radiation means shade or post-sunset cooling where thin water films freeze fast.
    if sample.shortwave_radiation_wm2 < 25.0 and adjusted_temp_c <= 1.5:
        score += 0.20
    elif sample.shortwave_radiation_wm2 < 100.0 and adjusted_temp_c <= 0.5:
        score += 0.10

    # High pass elevation increases wind chill and shaded-corner icing.
    if elevation_m >= 2400.0 and adjusted_temp_c <= 2.0:
        score += 0.10

    return round(min(1.0, max(0.0, score)), 2)


def compute_fog_risk_score(adjusted_temp_c: float, sample: WeatherSample) -> float:
    """Return a 0.0 to 1.0 dense-fog pile-up risk score from visibility and dew-point spread."""
    vis = sample.visibility_m
    spread_c = adjusted_temp_c - sample.dew_point_c

    if vis <= 100.0:
        score = 0.95
    elif vis <= 200.0:
        score = 0.80
    elif vis <= 500.0:
        score = 0.55
    elif vis <= 1000.0:
        score = 0.30
    else:
        score = 0.05

    # Calm air with near-zero dew-point spread lets fog thicken rapidly near rivers/fields.
    if spread_c <= 1.5 and sample.wind_speed_kmh <= 10.0:
        score += 0.15

    return round(min(1.0, max(0.0, score)), 2)


def assess_segment(
    segment_index: int,
    waypoint: Waypoint,
    sample: WeatherSample,
) -> SegmentRisk:
    """Score a single road segment for both black ice and dense highway fog."""
    adj_temp = adjust_temp_for_elevation(
        sample.temp_c,
        waypoint.elevation_m,
        sample.grid_elevation_m,
    )
    spread = round(adj_temp - sample.dew_point_c, 2)
    ice_score = compute_black_ice_score(adj_temp, sample, waypoint.elevation_m)
    fog_score = compute_fog_risk_score(adj_temp, sample)

    if ice_score >= 0.68 or fog_score >= 0.78 or sample.snowfall_cm >= 1.0:
        level = RiskLevel.RED
    elif ice_score >= 0.38 or fog_score >= 0.45 or adj_temp <= 1.5:
        level = RiskLevel.AMBER
    else:
        level = RiskLevel.GREEN

    if ice_score >= fog_score and ice_score >= 0.38:
        if sample.snowfall_cm >= 0.5:
            primary_hazard = "Snow & Slush Accumulation"
            advisory = (
                f"Sub-freezing road at {waypoint.elevation_m:.0f}m ({adj_temp:.1f} C) with active "
                "snow. Keep steady momentum in low gear and fit snow chains before steep climbs."
            )
        else:
            primary_hazard = "Black Ice Risk"
            advisory = (
                f"Surface moisture near {adj_temp:.1f} C at {waypoint.elevation_m:.0f}m can "
                "flash-freeze on shaded bends. Avoid sudden braking and keep 3x following gap."
            )
    elif fog_score >= 0.45:
        primary_hazard = "Dense Winter Fog"
        advisory = (
            f"Visibility down to {sample.visibility_m:.0f}m (dew spread {spread:.1f} C). "
            "Use low-beam fog lights, never stop in active lanes, and match convoy speed."
        )
    else:
        primary_hazard = "Clear Winter Conditions"
        advisory = (
            f"Road surface stable around {adj_temp:.1f} C with {sample.visibility_m:.0f}m "
            "visibility. Continue normal winter caution."
        )

    return SegmentRisk(
        segment_index=segment_index,
        lat=round(waypoint.lat, 5),
        lon=round(waypoint.lon, 5),
        km_marker=round(waypoint.km_marker, 1),
        elevation_m=round(waypoint.elevation_m, 1),
        adjusted_temp_c=adj_temp,
        dew_point_spread_c=spread,
        visibility_m=round(sample.visibility_m, 0),
        black_ice_score=ice_score,
        fog_risk_score=fog_score,
        risk_level=level,
        primary_hazard=primary_hazard,
        advisory=advisory,
    )


def build_driver_voice_script(
    corridor_name: str,
    overall_risk: RiskLevel,
    worst_segment: SegmentRisk,
    snow_chains_recommended: bool,
) -> tuple[str, str]:
    """Generate concise English and Hindi voice briefings suitable for Amazon Polly."""
    if overall_risk == RiskLevel.RED:
        chain_en = " Snow chains are strongly recommended." if snow_chains_recommended else ""
        en = (
            f"HimPath alert for {corridor_name}. High risk detected near kilometer "
            f"{worst_segment.km_marker:.0f} at {worst_segment.elevation_m:.0f} meters. "
            f"{worst_segment.primary_hazard} with {worst_segment.adjusted_temp_c:.0f} degrees "
            f"Celsius and {worst_segment.visibility_m:.0f} meters visibility.{chain_en} "
            "Slow down early and start your convoy check-in timer before entering low-signal zones."
        )
        chain_hi = " Kripya snow chains zaroor lagayein." if snow_chains_recommended else ""
        hi = (
            f"HimPath chetavani: {corridor_name} par kilometer {worst_segment.km_marker:.0f} "
            f"ke paas {worst_segment.primary_hazard} ka khatra hai. "
            f"Tapman {worst_segment.adjusted_temp_c:.0f} degree aur drishyata "
            f"{worst_segment.visibility_m:.0f} meter hai.{chain_hi} "
            "Achanak brake na lagayein aur convoy timer chalu rakhein."
        )
        return en, hi

    if overall_risk == RiskLevel.AMBER:
        en = (
            f"HimPath advisory for {corridor_name}. Moderate caution near kilometer "
            f"{worst_segment.km_marker:.0f}: {worst_segment.primary_hazard}. "
            f"Temperature is {worst_segment.adjusted_temp_c:.0f} degrees Celsius. "
            "Watch shaded turns and keep extra braking distance."
        )
        hi = (
            f"HimPath soochna: {corridor_name} par kilometer {worst_segment.km_marker:.0f} "
            f"ke paas savdhani rakhein. Tapman {worst_segment.adjusted_temp_c:.0f} degree hai. "
            "Chhaon wale mod par dheere chalein aur doori banaye rakhein."
        )
        return en, hi

    en = (
        f"HimPath update for {corridor_name}. Route conditions look clear right now with "
        f"{worst_segment.visibility_m:.0f} meters visibility. Drive safely."
    )
    hi = (
        f"HimPath update: {corridor_name} par abhi rasta saaf hai aur drishyata "
        f"{worst_segment.visibility_m:.0f} meter hai. Surakshit yatra karein."
    )
    return en, hi


def assess_corridor(
    corridor_id: str,
    corridor_name: str,
    waypoints: list[Waypoint],
    samples: list[WeatherSample],
    source_mode: str = "live",
) -> RouteAssessment:
    """Aggregate segment-level winter physics into a full corridor assessment."""
    if not waypoints or len(waypoints) != len(samples):
        raise ValueError("waypoints and samples must be non-empty and equal length")

    segments = [
        assess_segment(idx, wp, sample)
        for idx, (wp, sample) in enumerate(zip(waypoints, samples))
    ]

    if any(seg.risk_level == RiskLevel.RED for seg in segments):
        overall = RiskLevel.RED
    elif any(seg.risk_level == RiskLevel.AMBER for seg in segments):
        overall = RiskLevel.AMBER
    else:
        overall = RiskLevel.GREEN

    worst_seg = max(
        segments,
        key=lambda seg: max(seg.black_ice_score, seg.fog_risk_score),
    )
    peak_elev = max(seg.elevation_m for seg in segments)
    min_temp = min(seg.adjusted_temp_c for seg in segments)
    min_vis = min(seg.visibility_m for seg in segments)
    max_ice = max(seg.black_ice_score for seg in segments)

    snow_chains = (peak_elev >= 2300.0 and max_ice >= 0.55) or any(
        s.snowfall_cm >= 0.5 for s in samples
    )

    summary = (
        f"{overall.value} risk along {corridor_name}. Worst stretch at km "
        f"{worst_seg.km_marker:.1f} ({worst_seg.elevation_m:.0f}m): "
        f"{worst_seg.primary_hazard} ({worst_seg.adjusted_temp_c:.1f} C, "
        f"{worst_seg.visibility_m:.0f}m visibility)."
    )
    voice_en, voice_hi = build_driver_voice_script(
        corridor_name=corridor_name,
        overall_risk=overall,
        worst_segment=worst_seg,
        snow_chains_recommended=snow_chains,
    )

    return RouteAssessment(
        corridor_id=corridor_id,
        corridor_name=corridor_name,
        overall_risk=overall,
        snow_chains_recommended=snow_chains,
        peak_elevation_m=peak_elev,
        min_temp_c=min_temp,
        min_visibility_m=min_vis,
        max_black_ice_score=max_ice,
        summary=summary,
        voice_script_en=voice_en,
        voice_script_hi=voice_hi,
        segments=segments,
        source_mode=source_mode,
    )
