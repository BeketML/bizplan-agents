from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor

from bizplan.conversations.models import Conversation
from bizplan.conversations.repository import MessageRepository


def search_conversations(
    conversations: Iterable[Conversation], messages: MessageRepository, search: str
) -> list[Conversation]:
    """Return the conversations that have the text in the title or in a message, in the same order."""
    search = search.lower()

    def matches(conversation: Conversation) -> bool:
        if search in (conversation.title or "").lower():
            return True
        return any(search in message.text.lower() for message in messages.of_conversation(conversation.conversation_id))

    candidates = list(conversations)
    with ThreadPoolExecutor(max_workers=10) as executor:
        found = list(executor.map(matches, candidates))
    return [conversation for conversation, match in zip(candidates, found, strict=True) if match]
