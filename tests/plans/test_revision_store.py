from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from bizplan.plans.revision_store import RevisionStore


def test_each_text_is_a_new_revision(s3):
    store = RevisionStore(s3, "plans")
    assert store.save("p1", "Жоспар") == 1
    s3.put_object(Bucket="plans", Key="plans/p1/revisions/9.md", Body=b"")
    s3.put_object(Bucket="plans", Key="plans/p10/revisions/50.md", Body=b"")
    assert store.save("p1", "text") == 10
    assert store.save("p1", "text") == 11

    saved = s3.get_object(Bucket="plans", Key="plans/p1/revisions/1.md")
    assert saved["Body"].read().decode() == "Жоспар"
    assert saved["ContentType"] == "text/markdown; charset=utf-8"


def test_simultaneous_save_does_not_overwrite_a_revision(s3, monkeypatch):
    store = RevisionStore(s3, "plans")
    monkeypatch.setattr(store, "_latest_revision", lambda plan_id: 0)  # both requests see no revisions
    assert store.save("p1", "first") == 1
    assert store.save("p1", "second") == 2
    assert s3.get_object(Bucket="plans", Key="plans/p1/revisions/1.md")["Body"].read() == b"first"


def test_other_errors_are_not_repeated():
    s3 = MagicMock()
    s3.get_paginator.return_value.paginate.return_value = [{}]
    s3.put_object.side_effect = ClientError({"Error": {"Code": "AccessDenied"}}, "PutObject")
    with pytest.raises(ClientError):
        RevisionStore(s3, "plans").save("p1", "text")
    s3.put_object.assert_called_once()


def test_nothing_is_saved_if_the_revisions_are_unknown():
    s3 = MagicMock()
    s3.get_paginator.side_effect = RuntimeError
    with pytest.raises(RuntimeError):
        RevisionStore(s3, "plans").save("p1", "text")
    s3.put_object.assert_not_called()
