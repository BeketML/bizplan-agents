"""The consultant: an agent that answers questions about the company. The orchestrator uses it as a tool."""

import logging

from strands import tool
from strands.models import Model

from business_plan_assistant.agents.model import create_agent
from business_plan_assistant.agents.prompts import PromptStore, render
from business_plan_assistant.knowledge.search import KnowledgeBase

logger = logging.getLogger(__name__)


class Consultant:
    def __init__(self, model: Model, prompts: PromptStore, prompt_id: str, knowledge_base: KnowledgeBase):
        self._model = model
        self._prompts = prompts
        self._prompt_id = prompt_id
        self._knowledge_base = knowledge_base

    @tool(
        name="consultant_manager",
        description="Answers questions about the company, its services and its documents from the knowledge base. "
        "The prompt must be a complete question that is clear without the chat history.",
    )
    def answer(self, prompt: str) -> str:
        try:
            template = self._prompts.get(self._prompt_id)
            agent = create_agent(self._model, template.system, [self.search])
            return str(agent(render(template.user, query=prompt, chat_history="")))
        except Exception:
            logger.exception("The consultant agent failed")
            return "Error: the consultant is not available."

    @tool(
        name="search_vector_db",
        description="Search the company knowledge base for the information that is most relevant to the query.",
    )
    def search(self, condensed_query: str) -> str:
        try:
            passages = self._knowledge_base.search(condensed_query)
        except Exception:
            logger.exception("Knowledge base search failed")
            return "Error: the knowledge base is not available."
        logger.info("Knowledge base search returned %d passages", len(passages))
        return "\n\n".join(passage.text for passage in passages) or "No relevant information found."
