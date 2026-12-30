import logging
import os

from business_plan_assistant.platform.api_client import ApiClient

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES = ("kk", "ru", "en")


def default_language() -> str:
    language = os.environ.get("DEFAULT_LANGUAGE", "ru")
    if language not in SUPPORTED_LANGUAGES:
        raise RuntimeError(f"DEFAULT_LANGUAGE must be one of {', '.join(SUPPORTED_LANGUAGES)}")
    return language


def detect_language(api: ApiClient, text: str, default: str) -> str:
    """Return kk, ru or en. If the API fails or returns another value, return the default language."""
    # API Gateway rejects a request line of more than 10 KB, and one Cyrillic letter takes 6 bytes in a URL.
    params = {"query": text[:1000], "chat_history": ""}
    try:
        language = api.call("GET", "/messages/language", params=params).get("language_code")
    except Exception as error:
        # The message of the error contains the URL, and the URL contains the text of the user.
        logger.error("Language detection failed: %s", type(error).__name__)
        return default
    return language if language in SUPPORTED_LANGUAGES else default
