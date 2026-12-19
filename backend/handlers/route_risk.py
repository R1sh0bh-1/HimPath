"""Lambda handlers for listing winter corridors, computing route risk, and Polly voice."""

import os

import boto3
from handlers.common import json_response, logger, parse_json_body, tracer
from himpath_core.clients import fetch_corridor_waypoints, fetch_weather_samples
from himpath_core.corridors import get_corridor_preset, list_corridors
from himpath_core.physics import assess_corridor


def evaluate_corridor_payload(
    corridor_id: str, hour_offset: int = 0, scenario: str = "live"
) -> dict:
    preset = get_corridor_preset(corridor_id)
    waypoints, live_geometry = fetch_corridor_waypoints(preset)
    samples, weather_mode = fetch_weather_samples(
        waypoints, hour_offset=hour_offset, scenario=scenario
    )
    mode = weather_mode if live_geometry else f"{weather_mode}_cached_route"
    assessment = assess_corridor(
        corridor_id=preset.id,
        corridor_name=preset.name,
        waypoints=waypoints,
        samples=samples,
        source_mode=mode,
    )
    result = assessment.to_dict()
    result["corridor"] = preset.to_dict()
    return result


def synthesize_voice_clip(text: str, lang: str = "en", corridor_id: str = "route") -> dict:
    """Synthesize a Hindi or English driver alert using Amazon Polly and store in S3."""
    bucket = os.environ.get("MEDIA_BUCKET", "")
    voice_id = "Kajal" if lang == "hi" else "Aditi"
    polly_lang = "hi-IN" if lang == "hi" else "en-IN"

    if not bucket:
        return {
            "audio_url": None,
            "voice_id": voice_id,
            "language": polly_lang,
            "text": text,
            "mode": "text_only_local",
        }

    polly = boto3.client("polly")
    s3 = boto3.client("s3")
    resp = polly.synthesize_speech(
        Text=text,
        OutputFormat="mp3",
        VoiceId=voice_id,
        Engine="neural" if voice_id == "Kajal" else "standard",
        LanguageCode=polly_lang,
    )
    audio_bytes = resp["AudioStream"].read()
    key = f"voice/{corridor_id}-{lang}.mp3"
    s3.put_object(Bucket=bucket, Key=key, Body=audio_bytes, ContentType="audio/mpeg")
    presigned = s3.generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": key}, ExpiresIn=900
    )
    return {
        "audio_url": presigned,
        "voice_id": voice_id,
        "language": polly_lang,
        "text": text,
        "mode": "polly_s3",
    }


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def list_corridors_handler(event: dict, context: object) -> dict:
    return json_response(200, {"corridors": [c.to_dict() for c in list_corridors()]})


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def route_risk_handler(event: dict, context: object) -> dict:
    body = parse_json_body(event)
    corridor_id = body.get("corridor_id", "manali-sissu")
    hour_offset = int(body.get("hour_offset", 0))
    scenario = str(body.get("scenario", "live"))

    try:
        data = evaluate_corridor_payload(
            corridor_id=corridor_id,
            hour_offset=hour_offset,
            scenario=scenario,
        )
        return json_response(200, data)
    except KeyError as exc:
        return json_response(404, {"error": str(exc)})
    except Exception as exc:
        logger.exception("Failed to evaluate corridor risk")
        return json_response(500, {"error": str(exc)})


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def voice_alert_handler(event: dict, context: object) -> dict:
    body = parse_json_body(event)
    text = str(body.get("text", "")).strip()
    lang = str(body.get("lang", "en"))
    corridor_id = str(body.get("corridor_id", "route"))
    if not text:
        return json_response(400, {"error": "text is required"})

    try:
        result = synthesize_voice_clip(text=text, lang=lang, corridor_id=corridor_id)
        return json_response(200, result)
    except Exception as exc:
        logger.exception("Voice synthesis failed")
        return json_response(
            200,
            {"audio_url": None, "text": text, "mode": f"fallback:{exc}"},
        )
