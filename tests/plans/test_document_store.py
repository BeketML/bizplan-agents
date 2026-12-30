from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from business_plan_assistant.plans.document_store import DocumentStore


def test_each_document_is_a_new_version(s3):
    store = DocumentStore(s3, "documents")
    assert store.save("d1", "Жоспар") == "v1"
    s3.put_object(Bucket="documents", Key="d1/v9.md", Body=b"")
    s3.put_object(Bucket="documents", Key="d10/v50.md", Body=b"")
    assert store.save("d1", "text") == "v10"
    assert store.save("d1", "text") == "v11"

    saved = s3.get_object(Bucket="documents", Key="d1/v1.md")
    assert saved["Body"].read().decode() == "Жоспар"
    assert saved["ContentType"] == "text/markdown"


def test_simultaneous_save_does_not_overwrite_a_version(s3, monkeypatch):
    store = DocumentStore(s3, "documents")
    monkeypatch.setattr(store, "_last_version", lambda doc_id: 0)  # both requests see no versions
    assert store.save("d1", "first") == "v1"
    assert store.save("d1", "second") == "v2"
    assert s3.get_object(Bucket="documents", Key="d1/v1.md")["Body"].read() == b"first"


def test_other_errors_are_not_repeated():
    s3 = MagicMock()
    s3.get_paginator.return_value.paginate.return_value = [{}]
    s3.put_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "PutObject")
    with pytest.raises(ClientError):
        DocumentStore(s3, "documents").save("d1", "text")
    s3.put_object.assert_called_once()


def test_nothing_is_saved_if_the_versions_are_unknown():
    s3 = MagicMock()
    s3.get_paginator.side_effect = RuntimeError
    with pytest.raises(RuntimeError):
        DocumentStore(s3, "documents").save("d1", "text")
    s3.put_object.assert_not_called()
