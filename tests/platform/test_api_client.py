from unittest.mock import MagicMock

import pytest
import requests

from business_plan_assistant.platform.api_client import ApiClient


def test_call_joins_the_path_and_returns_json(monkeypatch):
    request = MagicMock()
    request.return_value.json.return_value = {"docs": []}
    monkeypatch.setattr(requests, "request", request)

    assert ApiClient("https://api.invalid/prod/").call("GET", "/chats/c1/docs", params={"a": 1}) == {"docs": []}
    request.assert_called_once_with("GET", "https://api.invalid/prod/chats/c1/docs", timeout=10, params={"a": 1})


def test_error_status_raises(monkeypatch):
    response = requests.Response()
    response.status_code = 404
    monkeypatch.setattr(requests, "request", lambda *args, **kwargs: response)
    with pytest.raises(requests.RequestException):
        ApiClient("https://api.invalid").call("GET", "/chats/c1")
