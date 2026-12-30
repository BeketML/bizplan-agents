"""Helpers for DynamoDB tables."""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from itertools import islice
from typing import Any

import boto3
from botocore.exceptions import ClientError

from bizplan.core.settings import require_env


def open_table(env_name: str):
    """Return the table whose name is in the environment variable."""
    return boto3.resource("dynamodb").Table(require_env(env_name))


def timestamp() -> str:
    """Return the current time in ISO 8601. The texts always have the same length, so they sort by time."""
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def query_items(table, **query) -> Iterator[dict]:
    """Yield the items of all result pages. It reads a page only when it is necessary."""
    # The paginator of botocore writes the last key as JSON, and Decimal keys fail.
    while True:
        page = table.query(**query)
        yield from page["Items"]
        if not page.get("LastEvaluatedKey"):
            return
        query["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def take_page[T](items: Iterator[T], limit: int, cursor_of: Callable[[T], str]) -> tuple[list[T], str | None]:
    """Return the first items, and the cursor of the last one if there are more."""
    page = list(islice(items, limit + 1))
    if len(page) <= limit:
        return page, None
    return page[:limit], cursor_of(page[limit - 1])


def update_item(table, **update) -> dict | None:
    """Update an item and return it. Return None if the condition fails."""
    try:
        return table.update_item(**update, ReturnValues="ALL_NEW")["Attributes"]
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return None
        raise


def set_fields(table, key: dict[str, str], fields: dict[str, Any]) -> dict | None:
    """Set the fields and `updated_at`, and return the item. Return None if the item does not exist."""
    values = {**fields, "updated_at": timestamp()}
    return update_item(
        table,
        Key=key,
        UpdateExpression="SET " + ", ".join(f"#{name} = :{name}" for name in values),
        ConditionExpression="attribute_exists(#key)",
        ExpressionAttributeNames={"#key": next(iter(key)), **{f"#{name}": name for name in values}},
        ExpressionAttributeValues={f":{name}": value for name, value in values.items()},
    )
