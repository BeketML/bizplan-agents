"""The base of the API Lambdas: CORS, JSON, validation and error responses."""

import json
from decimal import Decimal
from typing import Any

from aws_lambda_powertools import Logger
from aws_lambda_powertools.event_handler import APIGatewayRestResolver, CORSConfig, Response
from aws_lambda_powertools.event_handler.exceptions import BadRequestError, ServiceError

DEFAULT_LIMIT = 50
MAX_LIMIT = 100
ERROR_CODES = {400: "invalid_request", 404: "not_found", 409: "conflict"}

logger = Logger()


def create_api() -> APIGatewayRestResolver:
    api = APIGatewayRestResolver(
        cors=CORSConfig(allow_origin="*", allow_headers=["Content-Type", "Authorization"], max_age=300),
        serializer=to_json,
        json_body_deserializer=parse_json,
    )

    @api.exception_handler(ServiceError)
    def client_error(error: ServiceError):
        logger.warning("Request refused: %s", error.msg)
        return _error(ERROR_CODES[error.status_code], error.msg), error.status_code

    @api.exception_handler(Exception)
    def unexpected_error(error: Exception):
        logger.exception("Request failed")
        return _error("internal_error", "An unexpected server error occurred."), 500

    return api


def _error(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def no_content() -> Response:
    return Response(status_code=204, body="")


def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=_to_number)


def _to_number(value: Any) -> int | float:
    """DynamoDB returns each number as Decimal."""
    if not isinstance(value, Decimal):
        raise TypeError(f"Cannot write {type(value).__name__} as JSON")
    return int(value) if value == value.to_integral_value() else float(value)


def parse_json(text: str) -> Any:
    """Parse JSON for DynamoDB, which accepts Decimal but not float."""
    # repr(float) has at most 17 digits, so the number always fits in the 38 digits of DynamoDB.
    return json.loads(text, parse_float=lambda number: Decimal(repr(float(number))))


def read_body(api: APIGatewayRestResolver) -> dict:
    """Return the JSON object of the current request. No body is the same as an empty object."""
    try:
        body = api.current_event.json_body
    except ValueError:
        raise BadRequestError("The body is not valid JSON") from None
    if body is None:
        return {}
    if not isinstance(body, dict):
        raise BadRequestError("The body must be a JSON object")
    return body


def read_text(fields: dict, name: str, allow_empty: bool = False) -> str:
    value = fields.get(name)
    if not isinstance(value, str):
        raise BadRequestError(f"{name} must be a text")
    if not value.strip() and not allow_empty:
        raise BadRequestError(f"{name} must not be empty")
    return value


def read_integer(fields: dict, name: str, minimum: int) -> int:
    value = fields.get(name)
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise BadRequestError(f"{name} must be an integer of {minimum} or more")
    return value


def read_limit(api: APIGatewayRestResolver) -> int:
    text = api.current_event.get_query_string_value("limit", str(DEFAULT_LIMIT))
    if not text.isdecimal() or not 1 <= int(text) <= MAX_LIMIT:
        raise BadRequestError(f"limit must be a number from 1 to {MAX_LIMIT}")
    return int(text)


def read_flag(api: APIGatewayRestResolver, name: str) -> bool:
    """Return True if a query parameter is "true"."""
    return api.current_event.get_query_string_value(name, "false").lower() == "true"
