from dataclasses import asdict, dataclass, field
from enum import StrEnum


class RiskLevel(StrEnum):
    GREEN = "GREEN"
    AMBER = "AMBER"
    RED = "RED"


class HazardCondition(StrEnum):
    DRY = "DRY"
    WET = "WET"
    SLUSH = "SLUSH"
    BLACK_ICE = "BLACK_ICE"
    DENSE_FOG = "DENSE_FOG"


@dataclass(frozen=True)
class Waypoint:
    lat: float
    lon: float
    elevation_m: float = 0.0
    km_marker: float = 0.0


@dataclass(frozen=True)
class WeatherSample:
    temp_c: float
    dew_point_c: float
    precipitation_mm: float
    snowfall_cm: float
    visibility_m: float
    shortwave_radiation_wm2: float
    wind_speed_kmh: float = 0.0
    prior_hour_temp_c: float | None = None
    prior_hour_precip_mm: float = 0.0
    grid_elevation_m: float | None = None


@dataclass(frozen=True)
class SegmentRisk:
    segment_index: int
    lat: float
    lon: float
    km_marker: float
    elevation_m: float
    adjusted_temp_c: float
    dew_point_spread_c: float
    visibility_m: float
    black_ice_score: float
    fog_risk_score: float
    risk_level: RiskLevel
    primary_hazard: str
    advisory: str

    def to_dict(self) -> dict:
        data = asdict(self)
        data["risk_level"] = self.risk_level.value
        return data


@dataclass(frozen=True)
class CorridorPreset:
    id: str
    name: str
    region: str
    corridor_type: str  # "mountain" or "highway"
    start_name: str
    end_name: str
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    summary: str
    dead_zone_note: str
    fallback_points: list[tuple[float, float, float]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "region": self.region,
            "corridor_type": self.corridor_type,
            "start_name": self.start_name,
            "end_name": self.end_name,
            "start_lat": self.start_lat,
            "start_lon": self.start_lon,
            "end_lat": self.end_lat,
            "end_lon": self.end_lon,
            "summary": self.summary,
            "dead_zone_note": self.dead_zone_note,
        }


@dataclass(frozen=True)
class HazardReport:
    hazard_id: str
    corridor_id: str
    lat: float
    lon: float
    condition: HazardCondition
    confidence: float
    notes: str
    reported_at: int
    ttl: int
    privacy_redacted: bool = False
    image_key: str | None = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["condition"] = self.condition.value
        return data


@dataclass(frozen=True)
class RouteAssessment:
    corridor_id: str
    corridor_name: str
    overall_risk: RiskLevel
    snow_chains_recommended: bool
    peak_elevation_m: float
    min_temp_c: float
    min_visibility_m: float
    max_black_ice_score: float
    summary: str
    voice_script_en: str
    voice_script_hi: str
    segments: list[SegmentRisk]
    source_mode: str = "live"

    def to_dict(self) -> dict:
        return {
            "corridor_id": self.corridor_id,
            "corridor_name": self.corridor_name,
            "overall_risk": self.overall_risk.value,
            "snow_chains_recommended": self.snow_chains_recommended,
            "peak_elevation_m": round(self.peak_elevation_m, 1),
            "min_temp_c": round(self.min_temp_c, 1),
            "min_visibility_m": round(self.min_visibility_m, 0),
            "max_black_ice_score": round(self.max_black_ice_score, 2),
            "summary": self.summary,
            "voice_script_en": self.voice_script_en,
            "voice_script_hi": self.voice_script_hi,
            "source_mode": self.source_mode,
            "segments": [seg.to_dict() for seg in self.segments],
        }
