from agent.copilot import build_deterministic_answer, check_vehicle_readiness
from handlers.hazard_vision import classify_road_condition
from himpath_core.models import HazardCondition


def test_vehicle_readiness_warns_hatchback_on_mountain_freeze():
    # Uses offline fallback or live telemetry safely; test check_vehicle_readiness directly.
    result = build_deterministic_answer(
        question="Can my hatchback cross without snow chains?",
        corridor_id="manali-sissu",
        vehicle_type="hatchback",
        has_snow_chains=False,
        scenario="sunset_freeze",
    )
    assert result["mode"] == "deterministic_grounded"
    assert "HOLD_OR_FIT_CHAINS" in result["answer"]
    assert "snow chains" in result["answer"].lower()


def test_check_vehicle_readiness_tool_shape():
    out = check_vehicle_readiness(
        corridor_id="yamuna-exp",
        vehicle_type="sedan",
        has_snow_chains=False,
    )
    assert "verdict" in out
    assert "reason" in out
    assert "telemetry" in out


def test_hazard_classifier_fallback_detects_fog_and_ice():
    fog_cond, _, _ = classify_road_condition(None, "Thick fog near Yamuna bridge", [])
    ice_cond, _, _ = classify_road_condition(None, "Slippery black ice glaze at bend", [])
    assert fog_cond == HazardCondition.DENSE_FOG
    assert ice_cond == HazardCondition.BLACK_ICE
