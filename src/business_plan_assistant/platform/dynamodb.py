"""Helpers for DynamoDB tables."""

import time
from collections.abc import Iterator
from itertools import islice
from typing import Any

import boto3
from botocore.exceptions import ClientError

from business_plan_assistant.platform.settings import require_env


def open_table(env_name: str):
    """Return the table whose name is in the environment variable."""
    return boto3.resource("dynamodb").Table(require_env(env_name))


def timestamp() -> int:
    return int(time.time())


def query_items(table, limit: int | None = None, **query) -> Iterator[dict]:
    """Yield the items of all result pages, but not more than the limit. It reads a page only when it is necessary."""
    if limit:
        query["Limit"] = limit
    return islice(_all_pages(table, query), limit)


def _all_pages(table, query: dict) -> Iterator[dict]:
    # The paginator of botocore cannot be used with a limit: it writes the last key as JSON, and Decimal keys fail.
    while True:
        page = table.query(**query)
        yield from page["Items"]
        if not page.get("LastEvaluatedKey"):
            return
        query = {**query, "ExclusiveStartKey": page["LastEvaluatedKey"]}


def update_existing(table, **update) -> bool:
    """Run update_item. Return False if its condition fails, so the target does not exist."""
    try:
        table.update_item(**update)
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
    return True


def set_fields(table, key: dict[str, str], fields: dict[str, Any]) -> bool:
    """Set the fields that are not None, and the modification date. Return False if the item does not exist."""
    values = {name: value for name, value in fields.items() if value is not None}
    values["last_modified_date"] = timestamp()
    return update_existing(
        table,
        Key=key,
        UpdateExpression="SET " + ", ".join(f"#{name} = :{name}" for name in values),
        ConditionExpression="attribute_exists(#pk)",
        ExpressionAttributeNames={"#pk": next(iter(key)), **{f"#{name}": name for name in values}},
        ExpressionAttributeValues={f":{name}": value for name, value in values.items()},
    )
