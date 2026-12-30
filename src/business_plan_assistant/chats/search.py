from concurrent.futures import ThreadPoolExecutor

from business_plan_assistant.chats.models import Chat
from business_plan_assistant.chats.repository import ChatRepository, MessageRepository


def search_chats(chats: ChatRepository, messages: MessageRepository, user_id: str, keyword: str) -> list[str]:
    """Return the IDs of the chats that have the keyword in the title or in a message, newest first."""
    keyword = keyword.lower()

    def matches(chat: Chat) -> bool:
        if keyword in (chat.title or "").lower():
            return True
        return any(keyword in message.text.lower() for message in messages.of_chat(chat.id))

    candidates = chats.of_owner(user_id)
    with ThreadPoolExecutor(max_workers=10) as executor:
        found = list(executor.map(matches, candidates))
    return [chat.id for chat, match in zip(candidates, found, strict=True) if match]
