"""Local FastAPI server mirroring API Gateway routes for instant local UI development."""

import base64
import time
import uuid

from agent.copilot import ask_copilot
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from handlers.hazard_vision import (
    HAZARD_TTL_SECONDS,
    MERGE_RADIUS_METERS,
    classify_road_condition,
    inspect_photo_privacy_and_labels,
)
from handlers.route_risk import evaluate_corridor_payload, synthesize_voice_clip
from himpath_core.corridors import list_corridors
from himpath_core.models import HazardReport
from himpath_core.physics import haversine_meters
from pydantic import BaseModel

app = FastAPI(title="HimPath Local API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory mirrors of DynamoDB tables when running locally without SAM/AWS.
LOCAL_HAZARDS: list[dict] = []
LOCAL_CROSSINGS: dict[str, dict] = {}


class RouteRiskRequest(BaseModel):
    corridor_id: str = "manali-sissu"
    hour_offset: int = 0
    scenario: str = "live"


class VoiceRequest(BaseModel):
    text: str
    lang: str = "en"
    corridor_id: str = "manali-sissu"


class CopilotRequest(BaseModel):
    question: str
    corridor_id: str = "manali-sissu"
    vehicle_type: str = "hatchback"
    has_snow_chains: bool = False
    scenario: str = "live"


class HazardRequest(BaseModel):
    corridor_id: str = "manali-sissu"
    lat: float
    lon: float
    notes: str = ""
    image_base64: str | None = None


class StartCrossingRequest(BaseModel):
    corridor_id: str = "manali-sissu"
    driver_name: str = "Traveler"
    contact: str = "emergency-contact@example.com"
    wait_seconds: int = 30


class CheckInRequest(BaseModel):
    crossing_id: str


@app.get("/health")
def health():
    return {"status": "ok", "mode": "local_fastapi"}


@app.get("/corridors")
def get_corridors():
    return {"corridors": [c.to_dict() for c in list_corridors()]}


@app.post("/route-risk")
def post_route_risk(req: RouteRiskRequest):
    try:
        return evaluate_corridor_payload(
            corridor_id=req.corridor_id,
            hour_offset=req.hour_offset,
            scenario=req.scenario,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/voice-alert")
def post_voice_alert(req: VoiceRequest):
    return synthesize_voice_clip(text=req.text, lang=req.lang, corridor_id=req.corridor_id)


@app.post("/copilot")
def post_copilot(req: CopilotRequest):
    return ask_copilot(
        question=req.question,
        corridor_id=req.corridor_id,
        vehicle_type=req.vehicle_type,
        has_snow_chains=req.has_snow_chains,
        scenario=req.scenario,
    )


@app.get("/hazards")
def get_hazards(corridor_id: str | None = None):
    now = int(time.time())
    active = [
        h for h in LOCAL_HAZARDS
        if h["ttl"] > now and (not corridor_id or h["corridor_id"] == corridor_id)
    ]
    return {"hazards": active}


@app.post("/hazards")
def post_hazard(req: HazardRequest):
    image_bytes = None
    if req.image_base64:
        image_bytes = base64.b64decode(req.image_base64.split(",")[-1])

    privacy = (
        inspect_photo_privacy_and_labels(image_bytes)
        if image_bytes
        else {"privacy_redacted": False, "labels": [], "used_rekognition": False}
    )
    condition, confidence, reason = classify_road_condition(
        image_bytes=image_bytes,
        notes=req.notes,
        labels=privacy["labels"],
    )

    now = int(time.time())
    ttl = now + HAZARD_TTL_SECONDS
    for item in LOCAL_HAZARDS:
        if item["ttl"] > now and item["corridor_id"] == req.corridor_id:
            dist = haversine_meters(req.lat, req.lon, float(item["lat"]), float(item["lon"]))
            if dist <= MERGE_RADIUS_METERS and item["condition"] == condition.value:
                item["ttl"] = ttl
                item["confirmations"] = item.get("confirmations", 1) + 1
                return {**item, "merged": True, "classification_reason": reason}

    report = HazardReport(
        hazard_id=str(uuid.uuid4())[:8],
        corridor_id=req.corridor_id,
        lat=req.lat,
        lon=req.lon,
        condition=condition,
        confidence=round(confidence, 2),
        notes=req.notes or reason,
        reported_at=now,
        ttl=ttl,
        privacy_redacted=bool(privacy["privacy_redacted"]),
    ).to_dict()
    report["confirmations"] = 1
    report["classification_reason"] = reason
    LOCAL_HAZARDS.append(report)
    return report


@app.post("/crossings/start")
def start_crossing(req: StartCrossingRequest):
    crossing_id = str(uuid.uuid4())[:8]
    now = int(time.time())
    record = {
        "crossing_id": crossing_id,
        "corridor_id": req.corridor_id,
        "driver_name": req.driver_name,
        "contact": req.contact,
        "status": "ACTIVE",
        "wait_seconds": req.wait_seconds,
        "started_at": now,
        "due_at": now + req.wait_seconds,
    }
    LOCAL_CROSSINGS[crossing_id] = record
    return record


@app.post("/crossings/checkin")
def checkin_crossing(req: CheckInRequest):
    record = LOCAL_CROSSINGS.get(req.crossing_id)
    if not record:
        raise HTTPException(status_code=404, detail="crossing_id not found")
    record["status"] = "CHECKED_IN"
    record["checked_in_at"] = int(time.time())
    return record


@app.get("/crossings/{crossing_id}")
def get_crossing(crossing_id: str):
    record = LOCAL_CROSSINGS.get(crossing_id)
    if not record:
        raise HTTPException(status_code=404, detail="crossing_id not found")
    if record["status"] == "ACTIVE" and int(time.time()) >= record["due_at"]:
        record["status"] = "OVERDUE_ALERT_SENT"
        record["escalated_at"] = int(time.time())
        record["alert_message"] = (
            f"HimPath Emergency Alert: {record['driver_name']} missed check-in on "
            f"{record['corridor_id']} (ID {crossing_id})."
        )
    return record
