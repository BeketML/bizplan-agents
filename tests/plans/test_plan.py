import pytest

from business_plan_assistant.chats.client import ChatClient
from business_plan_assistant.plans.client import PlanClient
from business_plan_assistant.plans.document_store import DocumentStore
from business_plan_assistant.plans.plan import Plan

BLOCKS = "/docs/d1/blocks"


def open_plan(api, s3=None) -> Plan:
    return Plan("c1", "d1", "en", PlanClient(api), ChatClient(api, 8), DocumentStore(s3, "documents"))


def test_refresh_saves_the_progress_and_clears_old_summaries(fake_api, block_record):
    records = [block_record("5.1", "a", "", summary="old"), block_record("1", "a", "b", summary="current")]
    api = fake_api({BLOCKS: {"blocks": records}})

    state = open_plan(api).refresh()

    assert ([block.id for block in state.complete], state.total, state.is_full) == (["1"], 2, False)
    assert api.writes == [
        ("PUT", "/docs/d1/blocks/5.1", {"summary": ""}),
        ("PATCH", "/chats/c1", {"doc_progress": 75}),
    ]


def test_refresh_continues_if_the_progress_is_not_saved(fake_api, block_record):
    api = fake_api({BLOCKS: {"blocks": [block_record("1", "a")]}, "/chats/c1": RuntimeError("internal")})
    assert open_plan(api).refresh().is_full


def test_plan_without_blocks(fake_api):
    api = fake_api({BLOCKS: {"blocks": []}})
    state = open_plan(api).refresh()
    assert (state.complete, state.total, state.is_full) == ([], 0, False)
    assert api.writes == []
    with pytest.raises(ValueError, match="no blocks"):
        open_plan(api).save_document()


def test_only_changed_blocks_are_summarized(fake_api, block_record):
    records = [block_record("1", "a"), block_record("2", "b", status="COMPLETED")]
    api = fake_api({BLOCKS: {"blocks": records}})
    plan = open_plan(api)
    complete = plan.refresh().complete
    api.writes.clear()

    assert plan.summarize(complete) is True
    assert api.writes == [("POST", "/docs/d1/blocks/1/summarize", None)]
    assert plan.summarize(complete[1:]) is False


def test_save_document(fake_api, block_record, s3):
    api = fake_api({BLOCKS: {"blocks": [block_record("1", "Bread")]}})
    plan = open_plan(api, s3)
    plan.save_document()
    assert plan.version == "v1"
    assert api.writes == [("PUT", "/docs/d1", {"last_version": "v1"})]
    assert b"Bread" in s3.get_object(Bucket="documents", Key="d1/v1.md")["Body"].read()


def test_document_stays_valid_if_its_record_is_not_updated(fake_api, block_record, s3):
    api = fake_api({BLOCKS: {"blocks": [block_record("1", "Bread")]}, "/docs/d1": RuntimeError("internal")})
    plan = open_plan(api, s3)
    plan.save_document()
    assert plan.version == "v1"
