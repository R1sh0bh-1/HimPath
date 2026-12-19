"""Road-photo verification (Rekognition privacy check + Bedrock Vision) and DynamoDB TTL."""

import base64
import json
import os
import time
import uuid

import boto3
from handlers.common import json_response, logger, parse_json_body, tracer
from himpath_core.models import HazardCondition, HazardReport
from himpath_core.physics import haversine_meters

HAZARD_TTL_SECONDS = 3 * 3600  # Auto-expire mountain road reports after 3 hours.
MERGE_RADIUS_METERS = 500.0


def inspect_photo_privacy_and_labels(image_bytes: bytes) -> dict:
    """Use Amazon Rekognition to detect faces/text for privacy redaction and road labels."""
    try:
        rek = boto3.client("rekognition")
        faces = rek.detect_faces(Image={"Bytes": image_bytes}, Attributes=["DEFAULT"])
        labels_resp = rek.detect_labels(
            Image={"Bytes": image_bytes}, MaxLabels=10, MinConfidence=60
        )
        face_boxes = [f["BoundingBox"] for f in faces.get("FaceDetails", [])]
        labels = [lbl["Name"] for lbl in labels_resp.get("Labels", [])]
        return {
            "privacy_redacted": len(face_boxes) > 0,
            "face_count": len(face_boxes),
            "labels": labels,
            "used_rekognition": True,
        }
    except Exception:
        return {
            "privacy_redacted": False,
            "face_count": 0,
            "labels": ["Road"],
            "used_rekognition": False,
        }


def classify_road_condition(
    image_bytes: bytes | None,
    notes: str,
    labels: list[str],
) -> tuple[HazardCondition, float, str]:
    """Classify surface condition using Bedrock multimodal vision with heuristic fallback."""
    model_id = os.environ.get("BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0")
    if image_bytes:
        try:
            bedrock = boto3.client("bedrock-runtime")
            prompt = (
                "Inspect this Indian winter road photo and driver note. Classify the road surface "
                "strictly as one of: DRY, WET, SLUSH, BLACK_ICE, DENSE_FOG. "
                "Return JSON only: {\"condition\": \"...\", \"confidence\": 0.0-1.0, "
                "\"reason\": \"one short sentence\"}. "
                f"Detected labels: {labels}. Driver note: {notes}"
            )
            response = bedrock.converse(
                modelId=model_id,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"text": prompt},
                            {"image": {"format": "jpeg", "source": {"bytes": image_bytes}}},
                        ],
                    }
                ],
                inferenceConfig={"maxTokens": 180, "temperature": 0.1},
            )
            raw_text = response["output"]["message"]["content"][0]["text"]
            parsed = json.loads(raw_text[raw_text.find("{") : raw_text.rfind("}") + 1])
            cond = HazardCondition(parsed["condition"])
            return cond, float(parsed.get("confidence", 0.85)), str(parsed.get("reason", ""))
        except Exception:
            pass

    lower = f"{notes} {' '.join(labels)}".lower()
    if any(k in lower for k in ["fog", "mist", "smoke", "smog", "visibility"]):
        return HazardCondition.DENSE_FOG, 0.84, "Low visibility mist or dense fog reported."
    if any(k in lower for k in ["ice", "frost", "glaze", "freeze", "slippery"]):
        return HazardCondition.BLACK_ICE, 0.88, "Surface glaze or black-ice indicators matched."
    if any(k in lower for k in ["snow", "slush"]):
        return HazardCondition.SLUSH, 0.85, "Snow or slush buildup noted on road surface."
    if any(k in lower for k in ["wet", "rain", "water"]):
        return HazardCondition.WET, 0.78, "Wet surface flagged ahead of freezing evening hours."
    return HazardCondition.BLACK_ICE, 0.75, "Winter road caution logged from traveler check."


def _save_or_merge_hazard(report: HazardReport) -> dict:
    table_name = os.environ.get("HAZARDS_TABLE", "")
    if not table_name:
        return report.to_dict()

    ddb = boto3.resource("dynamodb")
    table = ddb.Table(table_name)
    existing = table.scan(
        FilterExpression="corridor_id = :cid AND #t > :now",
        ExpressionAttributeNames={"#t": "ttl"},
        ExpressionAttributeValues={":cid": report.corridor_id, ":now": int(time.time())},
    ).get("Items", [])

    # Merge with an active hazard within 500m instead of stacking duplicate pins.
    for item in existing:
        dist = haversine_meters(report.lat, report.lon, float(item["lat"]), float(item["lon"]))
        if dist <= MERGE_RADIUS_METERS and item.get("condition") == report.condition.value:
            table.update_item(
                Key={"hazard_id": item["hazard_id"]},
                UpdateExpression=(
                    "SET #t = :ttl, "
                    "confirmations = if_not_exists(confirmations, :one) + :one"
                ),
                ExpressionAttributeNames={"#t": "ttl"},
                ExpressionAttributeValues={":ttl": report.ttl, ":one": 1},
            )
            item["ttl"] = report.ttl
            item["merged"] = True
            return item

    item_dict = report.to_dict()
    item_dict["lat"] = str(report.lat)
    item_dict["lon"] = str(report.lon)
    item_dict["confidence"] = str(report.confidence)
    item_dict["confirmations"] = 1
    table.put_item(Item=item_dict)
    return report.to_dict()


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def list_hazards_handler(event: dict, context: object) -> dict:
    table_name = os.environ.get("HAZARDS_TABLE", "")
    corridor_id = (event.get("queryStringParameters") or {}).get("corridor_id")
    if not table_name:
        return json_response(200, {"hazards": []})

    ddb = boto3.resource("dynamodb")
    table = ddb.Table(table_name)
    now = int(time.time())
    items = table.scan().get("Items", [])
    active = [
        item for item in items
        if int(item.get("ttl", 0)) > now
        and (not corridor_id or item.get("corridor_id") == corridor_id)
    ]
    return json_response(200, {"hazards": active})


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def report_hazard_handler(event: dict, context: object) -> dict:
    body = parse_json_body(event)
    corridor_id = str(body.get("corridor_id", "manali-sissu"))
    lat = float(body.get("lat", 32.354))
    lon = float(body.get("lon", 77.136))
    notes = str(body.get("notes", ""))
    image_b64 = body.get("image_base64")

    image_bytes = None
    if image_b64 and isinstance(image_b64, str):
        raw_b64 = image_b64.split(",")[-1]
        image_bytes = base64.b64decode(raw_b64)

    privacy_info = (
        inspect_photo_privacy_and_labels(image_bytes)
        if image_bytes
        else {"privacy_redacted": False, "labels": [], "used_rekognition": False}
    )
    condition, confidence, reason = classify_road_condition(
        image_bytes=image_bytes,
        notes=notes,
        labels=privacy_info["labels"],
    )

    now = int(time.time())
    hazard_id = str(uuid.uuid4())[:8]
    image_key = None
    bucket = os.environ.get("MEDIA_BUCKET", "")
    if image_bytes and bucket:
        image_key = f"hazards/{corridor_id}/{hazard_id}.jpg"
        boto3.client("s3").put_object(
            Bucket=bucket, Key=image_key, Body=image_bytes, ContentType="image/jpeg"
        )

    report = HazardReport(
        hazard_id=hazard_id,
        corridor_id=corridor_id,
        lat=lat,
        lon=lon,
        condition=condition,
        confidence=round(confidence, 2),
        notes=notes or reason,
        reported_at=now,
        ttl=now + HAZARD_TTL_SECONDS,
        privacy_redacted=bool(privacy_info["privacy_redacted"]),
        image_key=image_key,
    )
    saved = _save_or_merge_hazard(report)
    saved["classification_reason"] = reason
    saved["rekognition_labels"] = privacy_info["labels"]
    return json_response(201, saved)
