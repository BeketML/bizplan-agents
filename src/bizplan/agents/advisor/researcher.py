"""The researcher: an agent that answers questions about the company. The advisor uses it as a tool."""

import logging

from strands import tool
from strands.models import Model

from bizplan.agents.runtime.model import create_agent
from bizplan.agents.runtime.prompts import PromptStore, render
from bizplan.passages.knowledge_base import KnowledgeBase

logger = logging.getLogger(__name__)


class Researcher:
    def __init__(self, model: Model, prompts: PromptStore, prompt_id: str, knowledge_base: KnowledgeBase):
        self._model = model
        self._prompts = prompts
        self._prompt_id = prompt_id
        self._knowledge_base = knowledge_base

    @tool(
        name="ask_researcher",
        description="Answers messages about the company, its services and its documents from the knowledge base. "
        "The message must be clear without the history.",
    )
    def answer(self, message: str) -> str:
        try:
            prompt = self._prompts.get(self._prompt_id)
            agent = create_agent(self._model, prompt.system, [self.search])
            return str(agent(render(prompt.user, message=message)))
        except Exception:
            logger.exception("The researcher failed")
            return "Error: the researcher is not available."

    @tool(
        name="search_passages",
        description="Searches the documents of the company for the passages that are most relevant to the search query.",
    )
    def search(self, search_query: str) -> str:
        try:
            passages = self._knowledge_base.search(search_query)
        except Exception:
            logger.exception("The search in the knowledge base failed")
            return "Error: the knowledge base is not available."
        logger.info("The knowledge base returned %d passages", len(passages))
        return "\n\n".join(passage.text for passage in passages) or "No relevant passages found."
