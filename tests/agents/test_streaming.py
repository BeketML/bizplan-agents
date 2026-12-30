import pytest

from bizplan.agents.runtime.events import ConversationTitle, ModelChunk, ModelMessage
from bizplan.agents.runtime.streaming import ERROR_MESSAGE, Request, respond, stream_agent


def test_parse_request():
    assert Request.parse({"message": "Hi", "conversation_id": "c1"}) == Request("Hi", "c1")
    assert Request.parse({"message": "Hi"}) == Request("Hi", None)
    assert Request.parse({"message": "Hi", "conversation_id": None}) == Request("Hi", None)


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ("not an object", "The payload must be a JSON object"),
        ([], "The payload must be a JSON object"),
        ({}, "message must be a text and must not be empty"),
        ({"message": " "}, "message must be a text and must not be empty"),
        ({"message": ["Hi"]}, "message must be a text and must not be empty"),
        ({"message": "Hi", "conversation_id": "../plans/p1"}, "conversation_id is not valid"),
        ({"message": "Hi", "conversation_id": 7}, "conversation_id is not valid"),
    ],
)
def test_invalid_payload_is_one_error_event(collect, payload, message):
    expected = {"type": "error", "code": "invalid_request", "message": message}
    assert collect(respond(payload, None)) == [expected]


def test_client_does_not_see_the_exception(collect):
    async def answer(request):
        yield ConversationTitle(title=request.message)
        raise RuntimeError("internal")

    assert collect(respond({"message": "Hi"}, answer)) == [
        {"type": "conversation_title", "title": "Hi"},
        {"type": "error", "code": "internal_error", "message": ERROR_MESSAGE},
    ]


def test_stream_hides_internal_events(collect, fake_agent):
    agent = fake_agent(
        [
            {"init_event_loop": True},
            {"event": {"messageStop": {}}, "agent": "internal"},
            {"data": "Hi", "agent": "internal"},
            {"message": {"role": "assistant"}},
        ]
    )
    assert collect(stream_agent(agent, "Hi")) == [
        ModelChunk(chunk={"messageStop": {}}),
        ModelMessage(message={"role": "assistant"}),
    ]
