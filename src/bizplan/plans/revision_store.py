"""Revisions of plans in S3. Each revision is one object and never changes."""

import re

from botocore.exceptions import ClientError

CONFLICTS = ("PreconditionFailed", "ConditionalRequestConflict")
MAX_ATTEMPTS = 10


class RevisionStore:
    def __init__(self, s3, bucket: str):
        self._s3 = s3
        self._bucket = bucket

    def save(self, plan_id: str, text: str) -> int:
        """Save the text as the next revision and return its number."""
        first = self._latest_revision(plan_id) + 1
        for revision in range(first, first + MAX_ATTEMPTS):
            try:
                self._s3.put_object(
                    Bucket=self._bucket,
                    Key=f"{_folder(plan_id)}{revision}.md",
                    Body=text.encode("utf-8"),
                    ContentType="text/markdown; charset=utf-8",
                    IfNoneMatch="*",  # fail if a different request saved this revision first
                )
                return revision
            except ClientError as error:
                if error.response["Error"]["Code"] not in CONFLICTS:
                    raise
        raise RuntimeError(f"Cannot save a revision of plan {plan_id}: too many simultaneous revisions")

    def _latest_revision(self, plan_id: str) -> int:
        pages = self._s3.get_paginator("list_objects_v2").paginate(Bucket=self._bucket, Prefix=_folder(plan_id))
        keys = [item["Key"] for page in pages for item in page.get("Contents", [])]
        revisions = [int(match[1]) for key in keys if (match := re.search(r"/(\d+)\.md$", key))]
        return max(revisions, default=0)


def _folder(plan_id: str) -> str:
    return f"plans/{plan_id}/revisions/"
