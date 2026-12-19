"""Shared helpers for Lambda handlers (Powertools logging, JSON responses, request parsing)."""

import json
import logging
from typing import Any

try:
    from aws_lambda_powertools import Logger, Tracer
    logger = Logger(service="himpath")
    tracer = Tracer(service="himpath")
except ImportError:  # Local dev fallback when Powertools is not installed.
    _base_logger = logging.getLogger("himpath")

    class _LocalLogger:
        def inject_lambda_context(self, fn):
            return fn

        def __getattr__(self, name):
            return getattr(_base_logger, name)

    logger = _LocalLogger()

    class _NoOpTracer:
        def capture_lambda_handler(self, fn):
            return fn

        def capture_method(self, fn):
            return fn

    tracer = _NoOpTracer()


CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}


def json_response(status_code: int, body: Any) -> dict:
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(body, default=str),
    }


def parse_json_body(event: dict) -> dict:
    raw = event.get("body") or "{}"
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}
