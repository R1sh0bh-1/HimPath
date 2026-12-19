"""Strands Agents SDK copilot grounded strictly in live corridor telemetry and hazard tools."""

import os

from handlers.common import json_response, logger, parse_json_body, tracer
from handlers.route_risk import evaluate_corridor_payload

try:
    from strands import Agent, tool
    from strands.models import BedrockModel
except ImportError:
    Agent = None
    BedrockModel = None

    def tool(fn):
        return fn


@tool
def get_corridor_telemetry(corridor_id: str, scenario: str = "live") -> dict:
    """Fetch segment-by-segment winter black-ice, elevation, and fog risk for a corridor.

    Args:
        corridor_id: Corridor slug such as 'manali-sissu', 'shimla-narkanda', or 'yamuna-exp'.
        scenario: One of 'live', 'sunset_freeze', or 'dense_fog'.
    """
    data = evaluate_corridor_payload(corridor_id=corridor_id, scenario=scenario)
    return {
        "corridor_name": data["corridor_name"],
        "overall_risk": data["overall_risk"],
        "snow_chains_recommended": data["snow_chains_recommended"],
        "peak_elevation_m": data["peak_elevation_m"],
        "min_temp_c": data["min_temp_c"],
        "min_visibility_m": data["min_visibility_m"],
        "max_black_ice_score": data["max_black_ice_score"],
        "summary": data["summary"],
        "high_risk_segments": [
            {
                "km": s["km_marker"],
                "elevation_m": s["elevation_m"],
                "temp_c": s["adjusted_temp_c"],
                "visibility_m": s["visibility_m"],
                "hazard": s["primary_hazard"],
                "risk": s["risk_level"],
            }
            for s in data["segments"]
            if s["risk_level"] != "GREEN"
        ],
    }


@tool
def check_vehicle_readiness(
    corridor_id: str,
    vehicle_type: str,
    has_snow_chains: bool,
    scenario: str = "live",
) -> dict:
    """Check whether a specific vehicle setup is safe for current winter corridor conditions.

    Args:
        corridor_id: Corridor slug such as 'manali-sissu'.
        vehicle_type: Vehicle type such as 'hatchback', 'sedan', 'fwd_suv', or '4x4'.
        has_snow_chains: Whether snow chains are carried and ready to fit.
        scenario: One of 'live', 'sunset_freeze', or 'dense_fog'.
    """
    telemetry = get_corridor_telemetry(corridor_id=corridor_id, scenario=scenario)
    needs_chains = telemetry["snow_chains_recommended"]
    is_4x4 = "4x4" in vehicle_type.lower() or "awd" in vehicle_type.lower()

    if needs_chains and not has_snow_chains and not is_4x4:
        verdict = "HOLD_OR_FIT_CHAINS"
        reason = (
            f"{telemetry['corridor_name']} reaches {telemetry['peak_elevation_m']}m with "
            f"{telemetry['min_temp_c']} C and black-ice risk ({telemetry['max_black_ice_score']}). "
            f"A {vehicle_type} without snow chains should wait for midday thaw or fit chains first."
        )
    elif telemetry["min_visibility_m"] < 180:
        verdict = "CAUTION_LOW_VISIBILITY"
        reason = (
            f"Visibility drops to {telemetry['min_visibility_m']}m. Delay dawn/late-evening "
            "departure or travel in a slow low-beam convoy."
        )
    else:
        verdict = "GO_WITH_WINTER_CAUTION"
        reason = (
            f"Proceed carefully with {vehicle_type}. Watch shaded bends near "
            f"{telemetry['min_temp_c']} C and start the convoy timer before no-signal zones."
        )

    return {"verdict": verdict, "reason": reason, "telemetry": telemetry}


def build_deterministic_answer(
    question: str,
    corridor_id: str,
    vehicle_type: str = "hatchback",
    has_snow_chains: bool = False,
    scenario: str = "live",
) -> dict:
    """Grounded fallback response when Bedrock credentials or Strands are unavailable."""
    telemetry = get_corridor_telemetry(corridor_id=corridor_id, scenario=scenario)
    readiness = check_vehicle_readiness(
        corridor_id=corridor_id,
        vehicle_type=vehicle_type,
        has_snow_chains=has_snow_chains,
        scenario=scenario,
    )

    q_lower = question.lower()
    if any(w in q_lower for w in ["chain", "hatchback", "sedan", "car", "suv", "4x4", "vehicle"]):
        answer = f"{readiness['verdict']}: {readiness['reason']}"
    else:
        risk_segs = telemetry["high_risk_segments"]
        hotspot = (
            f" Key stretch: km {risk_segs[0]['km']} ({risk_segs[0]['elevation_m']}m, "
            f"{risk_segs[0]['hazard']})."
            if risk_segs
            else ""
        )
        answer = f"{telemetry['summary']}{hotspot} Vehicle note: {readiness['reason']}"

    return {
        "answer": answer,
        "mode": "deterministic_grounded",
        "telemetry": telemetry,
    }


def ask_copilot(
    question: str,
    corridor_id: str = "manali-sissu",
    vehicle_type: str = "hatchback",
    has_snow_chains: bool = False,
    scenario: str = "live",
) -> dict:
    """Run the Strands Agents Bedrock copilot, falling back safely if AWS is unconfigured."""
    if Agent is not None and os.environ.get("USE_BEDROCK_AGENT", "true").lower() == "true":
        try:
            model_id = os.environ.get("BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0")
            model = BedrockModel(model_id=model_id) if BedrockModel is not None else model_id
            agent = Agent(
                model=model,
                tools=[get_corridor_telemetry, check_vehicle_readiness],
                system_prompt=(
                    "You are HimPath, a concise Indian winter mountain and highway safety copilot. "
                    "Always call get_corridor_telemetry and check_vehicle_readiness before giving "
                    "advice. Never invent numbers outside tool outputs. Keep answers under 4 lines."
                ),
            )
            prompt = (
                f"Corridor: {corridor_id} | Scenario: {scenario} | Vehicle: {vehicle_type} | "
                f"Has snow chains: {has_snow_chains}. Question: {question}"
            )
            response = agent(prompt)
            return {
                "answer": str(response).strip(),
                "mode": "strands_bedrock",
            }
        except Exception as exc:
            logger.warning("Falling back from Strands/Bedrock agent: %s", exc)

    return build_deterministic_answer(
        question=question,
        corridor_id=corridor_id,
        vehicle_type=vehicle_type,
        has_snow_chains=has_snow_chains,
        scenario=scenario,
    )


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def copilot_handler(event: dict, context: object) -> dict:
    body = parse_json_body(event)
    question = str(body.get("question", "")).strip()
    if not question:
        return json_response(400, {"error": "question is required"})

    result = ask_copilot(
        question=question,
        corridor_id=str(body.get("corridor_id", "manali-sissu")),
        vehicle_type=str(body.get("vehicle_type", "hatchback")),
        has_snow_chains=bool(body.get("has_snow_chains", False)),
        scenario=str(body.get("scenario", "live")),
    )
    return json_response(200, result)
