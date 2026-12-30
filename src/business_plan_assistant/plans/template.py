"""The template of a new business plan. It is a JSON file in S3."""

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import boto3

from business_plan_assistant.platform.settings import require_env


@dataclass(frozen=True)
class TemplateBlock:
    id: str
    title: str
    content: dict[str, Any]


@lru_cache(maxsize=1)
def load_template() -> tuple[TemplateBlock, ...]:
    """Read the template. A warm Lambda keeps it, so deploy again after a change of the template."""
    response = boto3.client("s3").get_object(
        Bucket=require_env("TEMPLATES_BUCKET"),
        Key=os.environ.get("TEMPLATE_KEY", "business_plan_template.json"),
    )
    blocks = json.loads(response["Body"].read())["blocks"]
    return tuple(TemplateBlock(block["block_id"], block["title"], block["content"]) for block in blocks)
