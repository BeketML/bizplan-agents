"""The template of a new plan. It is a JSON file in S3."""

import json
import os
from functools import lru_cache
from typing import Any

import boto3

from bizplan.core.settings import require_env


@lru_cache(maxsize=1)
def load_template() -> list[dict[str, Any]]:
    """Return the sections. A warm Lambda keeps them, so deploy again after a change of the template."""
    response = boto3.client("s3").get_object(
        Bucket=require_env("TEMPLATE_BUCKET"),
        Key=os.environ.get("TEMPLATE_KEY", "plan_template.json"),
    )
    return json.loads(response["Body"].read())["sections"]
