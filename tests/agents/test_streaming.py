import pytest

from business_plan_assistant.agents.streaming import ERROR_MESSAGE, Request, respond, stream_agent


def test_parse_request():
    assert Request.parse('{"prompt": "Hi", "chat_id": "c1"}') == Request("Hi", "c1")
    assert Request.parse({"query": "Hi"}) == Request("Hi", None)
    assert Request.parse({"prompt": "Hi", "chat_id": ""}) == Request("Hi", None)
    assert Request.parse({"prompt": "Hi", "chat_id": 7}) == Request("Hi", "7")


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ("not json", "Invalid JSON payload"),
        ([], "Payload must be a dictionary"),
        ({}, "No prompt found. Please provide 'prompt' or 'query' key."),
        ({"prompt": ["Hi"]}, "No prompt found. Please provide 'prompt' or 'query' key."),
        ({"prompt": "Hi", "chat_id": "../docs/d1"}, "Invalid chat_id"),
    ],
)
def test_invalid_payload_is_one_error_event(collect, payload, message):
    assert collect(respond(payload, None)) == [{"error": message}]


def test_client_does_not_see_the_exception(collect):
    async def answer(request):
        yield {"title": request.query}
        raise RuntimeError("internal")

    assert collect(respond({"prompt": "Hi"}, answer)) == [{"title": "Hi"}, {"error": ERROR_MESSAGE}]


def test_stream_hides_internal_events(collect, fake_agent):
    agent = fake_agent(
        [
            {"init_event_loop": True},
            {"event": {"messageStop": {}}, "agent": "internal"},
            {"data": "Hi", "agent": "internal"},
            {"message": {"role": "assistant"}},
        ]
    )
    assert collect(stream_agent(agent, "Hi")) == [{"event": {"messageStop": {}}}, {"message": {"role": "assistant"}}]
