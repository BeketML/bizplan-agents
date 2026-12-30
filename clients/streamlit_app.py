"""Development client. It sends one question to a local or a deployed agent and shows the stream.

It does not save messages or titles. A real client does that with the chat API.
"""

import json
import os
import uuid
from collections.abc import Iterable, Iterator

import boto3
import requests
import streamlit as st


def ask_local(url: str, payload: dict) -> Iterable[bytes]:
    response = requests.post(url, json=payload, stream=True, timeout=300)
    response.raise_for_status()
    return response.iter_lines()


def ask_deployed(runtime_arn: str, session_id: str, payload: dict) -> Iterable[bytes]:
    region = runtime_arn.split(":")[3]
    response = boto3.client("bedrock-agentcore", region_name=region).invoke_agent_runtime(
        agentRuntimeArn=runtime_arn,
        runtimeSessionId=session_id,
        payload=json.dumps(payload).encode(),
    )
    # A larger chunk waits until it is full, and short events come late.
    return response["response"].iter_lines(chunk_size=1)


def read_events(lines: Iterable[bytes]) -> Iterator[dict]:
    for line in lines:
        if line.startswith(b"data: "):
            event = json.loads(line.removeprefix(b"data: "))
            if isinstance(event, dict):
                yield event


def show_answer(events: Iterable[dict]) -> None:
    title = st.empty()
    reasoning = st.expander("Reasoning").empty()
    answer = st.chat_message("assistant").empty()
    raw_events = []
    answer_text = reasoning_text = ""
    try:
        for event in events:
            raw_events.append(event)
            if "error" in event:
                st.error(event["error"])
            elif "title" in event:
                title.subheader(event["title"])
            elif event.get("type") in ("status", "document_generated"):
                st.info(event["content"])

            delta = event.get("event", {}).get("contentBlockDelta", {}).get("delta", {})
            if "text" in delta:
                answer_text += delta["text"]
                answer.markdown(answer_text)
            elif "reasoningContent" in delta:
                reasoning_text += delta["reasoningContent"].get("text", "")
                reasoning.markdown(reasoning_text)
    finally:
        with st.expander("Raw events"):
            st.json(raw_events)


def main() -> None:
    st.set_page_config(page_title="Business Plan Assistant", layout="wide")
    st.title("Business Plan Assistant")
    session_id = st.session_state.setdefault("session_id", str(uuid.uuid4()))

    with st.sidebar:
        url = st.text_input("Local agent", os.environ.get("AGENT_URL", "http://localhost:8080/invocations"))
        arn = st.text_input("Runtime ARN (used instead of the local agent)", os.environ.get("AGENT_RUNTIME_ARN", ""))
        chat_id = st.text_input("Chat ID (optional)")

    question = st.chat_input("Your question")
    if not question:
        return

    st.chat_message("user").write(question)
    payload = {"prompt": question, **({"chat_id": chat_id} if chat_id else {})}
    try:
        lines = ask_deployed(arn, session_id, payload) if arn else ask_local(url, payload)
        show_answer(read_events(lines))
    except Exception as error:
        st.exception(error)


main()
