"""Dead-zone convoy crossing timer backed by AWS Step Functions, DynamoDB, and SNS."""

import json
import os
import time
import uuid

import boto3
from handlers.common import json_response, logger, parse_json_body, tracer


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def start_crossing_handler(event: dict, context: object) -> dict:
    body = parse_json_body(event)
    corridor_id = str(body.get("corridor_id", "manali-sissu"))
    driver_name = str(body.get("driver_name", "Traveler"))
    contact_email = str(body.get("contact", "emergency-contact@example.com"))
    wait_seconds = max(10, min(14400, int(body.get("wait_seconds", 1800))))

    crossing_id = str(uuid.uuid4())[:8]
    now = int(time.time())
    due_at = now + wait_seconds

    table_name = os.environ.get("CROSSINGS_TABLE", "")
    if table_name:
        boto3.resource("dynamodb").Table(table_name).put_item(
            Item={
                "crossing_id": crossing_id,
                "corridor_id": corridor_id,
                "driver_name": driver_name,
                "contact": contact_email,
                "status": "ACTIVE",
                "started_at": now,
                "due_at": due_at,
                "ttl": now + 86400,
            }
        )

    sm_arn = os.environ.get("CONVOY_STATE_MACHINE_ARN", "")
    execution_arn = None
    if sm_arn:
        sfn = boto3.client("stepfunctions")
        exec_resp = sfn.start_execution(
            stateMachineArn=sm_arn,
            name=f"crossing-{crossing_id}-{now}",
            input=json.dumps(
                {
                    "crossing_id": crossing_id,
                    "corridor_id": corridor_id,
                    "driver_name": driver_name,
                    "contact": contact_email,
                    "wait_seconds": wait_seconds,
                }
            ),
        )
        execution_arn = exec_resp["executionArn"]

    return json_response(
        201,
        {
            "crossing_id": crossing_id,
            "corridor_id": corridor_id,
            "driver_name": driver_name,
            "status": "ACTIVE",
            "wait_seconds": wait_seconds,
            "due_at": due_at,
            "execution_arn": execution_arn,
        },
    )


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def checkin_crossing_handler(event: dict, context: object) -> dict:
    body = parse_json_body(event)
    crossing_id = str(body.get("crossing_id", "")).strip()
    if not crossing_id:
        return json_response(400, {"error": "crossing_id is required"})

    table_name = os.environ.get("CROSSINGS_TABLE", "")
    if table_name:
        boto3.resource("dynamodb").Table(table_name).update_item(
            Key={"crossing_id": crossing_id},
            UpdateExpression="SET #s = :s, checked_in_at = :t",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": "CHECKED_IN", ":t": int(time.time())},
        )

    return json_response(200, {"crossing_id": crossing_id, "status": "CHECKED_IN"})


@logger.inject_lambda_context
@tracer.capture_lambda_handler
def get_crossing_handler(event: dict, context: object) -> dict:
    """Return current crossing status so the UI can poll Step Functions progress."""
    path_params = event.get("pathParameters") or {}
    crossing_id = str(path_params.get("crossing_id", "")).strip()
    if not crossing_id:
        return json_response(400, {"error": "crossing_id is required"})

    table_name = os.environ.get("CROSSINGS_TABLE", "")
    if not table_name:
        return json_response(404, {"error": "crossing_id not found"})

    item = boto3.resource("dynamodb").Table(table_name).get_item(
        Key={"crossing_id": crossing_id}
    ).get("Item")
    if not item:
        return json_response(404, {"error": "crossing_id not found"})

    if item.get("status") == "OVERDUE_ALERT_SENT" and "alert_message" not in item:
        item["alert_message"] = (
            f"HimPath Emergency Alert: {item.get('driver_name', 'Traveler')} missed "
            f"check-in on {item.get('corridor_id', 'route')} (ID {crossing_id})."
        )
    return json_response(200, item)


def check_crossing_step(event: dict, context: object) -> dict:
    """Step Functions task: inspect DynamoDB to see if driver checked in safely."""
    crossing_id = event["crossing_id"]
    table_name = os.environ.get("CROSSINGS_TABLE", "")
    if not table_name:
        return {"crossing_id": crossing_id, "status": "ACTIVE"}

    item = boto3.resource("dynamodb").Table(table_name).get_item(
        Key={"crossing_id": crossing_id}
    ).get("Item", {})
    return {"crossing_id": crossing_id, "status": item.get("status", "ACTIVE")}


def escalate_crossing_step(event: dict, context: object) -> dict:
    """Step Functions task: publish emergency SNS alert when a pass crossing is overdue."""
    crossing_id = event["crossing_id"]
    corridor_id = event.get("corridor_id", "unknown")
    driver_name = event.get("driver_name", "Traveler")
    contact = event.get("contact", "")

    table_name = os.environ.get("CROSSINGS_TABLE", "")
    if table_name:
        boto3.resource("dynamodb").Table(table_name).update_item(
            Key={"crossing_id": crossing_id},
            UpdateExpression="SET #s = :s, escalated_at = :t",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": "OVERDUE_ALERT_SENT", ":t": int(time.time())},
        )

    topic_arn = os.environ.get("CONVOY_ALERT_TOPIC_ARN", "")
    message = (
        f"HimPath Emergency Alert: {driver_name} missed their check-in on {corridor_id} "
        f"(crossing ID {crossing_id}). Contact listed: {contact}. "
        "Please attempt satellite/radio check or contact local highway control."
    )
    if topic_arn:
        boto3.client("sns").publish(
            TopicArn=topic_arn,
            Subject=f"HimPath Overdue Pass Alert: {corridor_id}",
            Message=message,
        )

    return {"crossing_id": crossing_id, "status": "OVERDUE_ALERT_SENT", "message": message}
