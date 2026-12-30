"""The base of the API Lambdas: CORS, JSON and error responses."""

import json
from decimal import Decimal

from aws_lambda_powertools import Logger
from aws_lambda_powertools.event_handler import APIGatewayRestResolver, CORSConfig

logger = Logger()


def create_api(cors_max_age: int) -> APIGatewayRestResolver:
    api = APIGatewayRestResolver(
        cors=CORSConfig(allow_origin="*", allow_headers=["Content-Type", "Authorization"], max_age=cors_max_age),
        json_body_deserializer=parse_json,
    )

    @api.exception_handler(ValueError)
    def invalid_request(error: ValueError):
        logger.warning("Invalid request: %s", error)
        return {"error": f"Invalid request: {error}"}, 400

    @api.exception_handler(Exception)
    def unexpected_error(error: Exception):
        logger.exception("Internal server error")
        return {"error": "An unexpected server error occurred."}, 500

    return api


def parse_json(text: str):
    """Parse JSON for DynamoDB, which accepts Decimal but not float."""
    # repr(float) has at most 17 digits, so the number always fits in the 38 digits of DynamoDB.
    return json.loads(text, parse_float=lambda number: Decimal(repr(float(number))))


def read_body(api: APIGatewayRestResolver) -> dict:
    """Return the JSON object of the current request. No body is the same as an empty object."""
    body = api.current_event.json_body or {}
    if not isinstance(body, dict):
        raise ValueError("the body must be a JSON object")
    return body


def flag(api: APIGatewayRestResolver, name: str) -> bool:
    """Return True if a query parameter is "true"."""
    return api.current_event.get_query_string_value(name, "false").lower() == "true"
