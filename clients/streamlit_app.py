"""Development client. It sends one message to a local or a deployed agent and shows the events.

It does not save messages or titles. A real client does that with the API.
"""

import json
import os
import uuid
from collections.abc import Iterable, Iterator

import boto3
import requests
import streamlit as st


def send_to_local(url: str, payload: dict) -> Iterable[bytes]:
    response = requests.post(url, json=payload, stream=True, timeout=300)
    response.raise_for_status()
    return response.iter_lines()


def send_to_deployed(runtime_arn: str, session_id: str, payload: dict) -> Iterable[bytes]:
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
            yield json.loads(line.removeprefix(b"data: "))


def show_events(events: Iterable[dict]) -> None:
    title = st.empty()
    reasoning = st.expander("Reasoning").empty()
    answer = st.chat_message("assistant").empty()
    all_events = []
    answer_text = reasoning_text = ""
    try:
        for event in events:
            all_events.append(event)
            match event.get("type"):
                case "conversation_title":
                    title.subheader(event["title"])
                case "model_chunk":
                    delta = event["chunk"].get("contentBlockDelta", {}).get("delta", {})
                    if "text" in delta:
                        answer_text += delta["text"]
                        answer.markdown(answer_text)
                    elif "reasoningContent" in delta:
                        reasoning_text += delta["reasoningContent"].get("text", "")
                        reasoning.markdown(reasoning_text)
                case "plan_progress":
                    sections = f"{event['complete_sections']} of {event['total_sections']} sections are complete"
                    st.progress(event["progress_percent"], text=sections)
                case "revision_started":
                    st.info("The agent writes a new revision of the plan.")
                case "revision_created":
                    st.success(f"Revision {event['revision']} of plan {event['plan_id']} is ready.")
                case "error":
                    st.error(event["message"])
    finally:
        with st.expander("Events"):
            st.json(all_events)


def main() -> None:
    st.set_page_config(page_title="Bizplan Agents", layout="wide")
    st.title("Bizplan Agents")
    session_id = st.session_state.setdefault("session_id", str(uuid.uuid4()))

    with st.sidebar:
        url = st.text_input("Local agent", os.environ.get("AGENT_URL", "http://localhost:8080/invocations"))
        arn = st.text_input("Runtime ARN (used instead of the local agent)", os.environ.get("AGENT_RUNTIME_ARN", ""))
        conversation_id = st.text_input("Conversation ID (optional)")

    message = st.chat_input("Your message")
    if not message:
        return

    st.chat_message("user").write(message)
    payload = {"message": message, "conversation_id": conversation_id or None}
    try:
        lines = send_to_deployed(arn, session_id, payload) if arn else send_to_local(url, payload)
        show_events(read_events(lines))
    except Exception as error:
        st.exception(error)


main()
