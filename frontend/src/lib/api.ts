import { ConvoyCrossing, CorridorPreset, HazardPin, RouteAssessment } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed with ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export function fetchCorridors(): Promise<{ corridors: CorridorPreset[] }> {
  return apiFetch("/corridors");
}

export function fetchRouteRisk(
  corridorId: string,
  scenario: string = "live",
  hourOffset: number = 0
): Promise<RouteAssessment> {
  return apiFetch("/route-risk", {
    method: "POST",
    body: JSON.stringify({
      corridor_id: corridorId,
      scenario,
      hour_offset: hourOffset,
    }),
  });
}

export function fetchHazards(corridorId: string): Promise<{ hazards: HazardPin[] }> {
  return apiFetch(`/hazards?corridor_id=${encodeURIComponent(corridorId)}`);
}

export function submitHazardReport(payload: {
  corridor_id: string;
  lat: number;
  lon: number;
  notes: string;
  image_base64?: string | null;
}): Promise<HazardPin> {
  return apiFetch("/hazards", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function requestVoiceAlert(payload: {
  text: string;
  lang: "en" | "hi";
  corridor_id: string;
}): Promise<{ audio_url: string | null; text: string; mode: string }> {
  return apiFetch("/voice-alert", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function askCopilotQuestion(payload: {
  question: string;
  corridor_id: string;
  vehicle_type: string;
  has_snow_chains: boolean;
  scenario: string;
}): Promise<{ answer: string; mode: string }> {
  return apiFetch("/copilot", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function startConvoyCrossing(payload: {
  corridor_id: string;
  driver_name: string;
  contact: string;
  wait_seconds: number;
}): Promise<ConvoyCrossing> {
  return apiFetch("/crossings/start", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function checkinConvoyCrossing(crossingId: string): Promise<ConvoyCrossing> {
  return apiFetch("/crossings/checkin", {
    method: "POST",
    body: JSON.stringify({ crossing_id: crossingId }),
  });
}

export function pollConvoyCrossing(crossingId: string): Promise<ConvoyCrossing> {
  return apiFetch(`/crossings/${encodeURIComponent(crossingId)}`);
}
