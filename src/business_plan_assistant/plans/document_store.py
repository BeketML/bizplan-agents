"""Finished business plans in S3. Each version is one object, and a version never changes."""

import re

from botocore.exceptions import ClientError

CONFLICTS = ("PreconditionFailed", "ConditionalRequestConflict")
MAX_ATTEMPTS = 10


class DocumentStore:
    def __init__(self, s3, bucket: str):
        self._s3 = s3
        self._bucket = bucket

    def save(self, doc_id: str, text: str) -> str:
        """Save the text as the next version and return its name, for example v2."""
        first = self._last_version(doc_id) + 1
        for number in range(first, first + MAX_ATTEMPTS):
            try:
                self._s3.put_object(
                    Bucket=self._bucket,
                    Key=f"{doc_id}/v{number}.md",
                    Body=text.encode("utf-8"),
                    ContentType="text/markdown",
                    IfNoneMatch="*",  # fail if a different request saved this version first
                )
                return f"v{number}"
            except ClientError as error:
                if error.response["Error"]["Code"] not in CONFLICTS:
                    raise
        raise RuntimeError(f"Cannot save document {doc_id}: too many simultaneous versions")

    def _last_version(self, doc_id: str) -> int:
        pages = self._s3.get_paginator("list_objects_v2").paginate(Bucket=self._bucket, Prefix=f"{doc_id}/")
        keys = [item["Key"] for page in pages for item in page.get("Contents", [])]
        versions = [int(match[1]) for key in keys if (match := re.search(r"/v(\d+)\.md$", key))]
        return max(versions, default=0)
