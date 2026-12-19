"""Pure Python domain logic for HimPath winter route risk modeling."""

from himpath_core.corridors import CORRIDOR_PRESETS, get_corridor_preset, list_corridors
from himpath_core.models import (
    CorridorPreset,
    HazardCondition,
    HazardReport,
    RiskLevel,
    RouteAssessment,
    SegmentRisk,
    WeatherSample,
)
from himpath_core.physics import (
    adjust_temp_for_elevation,
    assess_corridor,
    assess_segment,
    build_driver_voice_script,
    compute_black_ice_score,
    haversine_meters,
)

__all__ = [
    "CORRIDOR_PRESETS",
    "CorridorPreset",
    "HazardCondition",
    "HazardReport",
    "RiskLevel",
    "RouteAssessment",
    "SegmentRisk",
    "WeatherSample",
    "adjust_temp_for_elevation",
    "assess_corridor",
    "assess_segment",
    "build_driver_voice_script",
    "compute_black_ice_score",
    "get_corridor_preset",
    "haversine_meters",
    "list_corridors",
]
