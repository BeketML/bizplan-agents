"""HTTP client that the agents use to call the API."""

import requests


class ApiClient:
    def __init__(self, base_url: str):
        self._base_url = base_url.rstrip("/")

    def call(self, method: str, path: str, **kwargs) -> dict:
        """Send a request and return the JSON body. Raise requests.RequestException if it fails."""
        response = requests.request(method, f"{self._base_url}{path}", timeout=10, **kwargs)
        response.raise_for_status()
        return response.json()
