from business_plan_assistant.plans.client import PlanClient


def test_open_uses_the_newest_document_or_creates_one(fake_api):
    api = fake_api({"/chats/c1/docs": {"docs": [{"doc_id": "newest"}, {"doc_id": "old"}]}})
    assert PlanClient(api).open("c1") == "newest"
    assert api.writes == []

    api = fake_api({"/chats/c1/docs": {"docs": []}})
    assert PlanClient(api).open("c1") == "new"
    assert api.writes == [("POST", "/chats/c1/docs", {})]


def test_block_id_cannot_change_the_path(fake_api):
    api = fake_api()
    PlanClient(api).save_answer("d1", "../../d2/blocks/1", "question_1", "Bread")
    body = {"question_id": "question_1", "answer": "Bread"}
    assert api.writes == [("PUT", "/docs/d1/blocks/..%2F..%2Fd2%2Fblocks%2F1/content", body)]
