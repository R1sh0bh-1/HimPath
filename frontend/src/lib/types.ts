export type RiskLevel = "GREEN" | "AMBER" | "RED";

export interface CorridorPreset {
  id: string;
  name: string;
  region: string;
  corridor_type: "mountain" | "highway";
  start_name: string;
  end_name: string;
  start_lat: number;
  start_lon: number;
  end_lat: number;
  end_lon: number;
  summary: string;
  dead_zone_note: string;
}

export interface SegmentRisk {
  segment_index: number;
  lat: number;
  lon: number;
  km_marker: number;
  elevation_m: number;
  adjusted_temp_c: number;
  dew_point_spread_c: number;
  visibility_m: number;
  black_ice_score: number;
  fog_risk_score: number;
  risk_level: RiskLevel;
  primary_hazard: string;
  advisory: string;
}

export interface RouteAssessment {
  corridor_id: string;
  corridor_name: string;
  overall_risk: RiskLevel;
  snow_chains_recommended: boolean;
  peak_elevation_m: number;
  min_temp_c: number;
  min_visibility_m: number;
  max_black_ice_score: number;
  summary: string;
  voice_script_en: string;
  voice_script_hi: string;
  source_mode: string;
  corridor?: CorridorPreset;
  segments: SegmentRisk[];
}

export interface HazardPin {
  hazard_id: string;
  corridor_id: string;
  lat: number;
  lon: number;
  condition: string;
  confidence: number;
  notes: string;
  reported_at: number;
  ttl: number;
  privacy_redacted?: boolean;
  confirmations?: number;
  classification_reason?: string;
}

export interface ConvoyCrossing {
  crossing_id: string;
  corridor_id: string;
  driver_name: string;
  contact: string;
  status: "ACTIVE" | "CHECKED_IN" | "OVERDUE_ALERT_SENT";
  wait_seconds: number;
  due_at: number;
  execution_arn?: string | null;
  alert_message?: string;
}
