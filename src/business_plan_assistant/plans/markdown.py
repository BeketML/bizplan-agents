"""The text of the finished business plan."""

from collections.abc import Iterable

from business_plan_assistant.plans.models import Block
from business_plan_assistant.plans.rules import in_plan_order

DISCLAIMERS = {
    "en": "This business plan was created by an AI assistant from the data of the user. The information is for "
    "reference only and is not a guarantee of the stated results. We recommend that you check the key figures "
    "yourself before you make investment decisions.",
    "kk": "Бұл бизнес-жоспарды ЖИ-көмекші пайдаланушы деректерінің негізінде жасады. Ақпарат анықтамалық сипатта "
    "және көрсетілген көрсеткіштерге қол жеткізу кепілдігі ретінде қарастырылмайды. Инвестициялық шешім "
    "қабылдамас бұрын негізгі көрсеткіштерді өз бетіңізше тексеруді ұсынамыз.",
    "ru": "Данный бизнес-план создан ИИ-помощником на базе данных пользователя. Информация носит справочный "
    "характер и не может рассматриваться как гарантия достижения указанных показателей. Мы рекомендуем проверять "
    "ключевые показатели самостоятельно перед принятием инвестиционных решений.",
}


def render_plan(blocks: Iterable[Block], language: str) -> str:
    sections = [f"# {block.title}\n{_block_text(block)}".rstrip() for block in in_plan_order(blocks)]
    sections.append(f"# Disclaimer\n\n<small>*{DISCLAIMERS[language]}*</small>")
    return "\n\n---\n\n".join(sections)


def _block_text(block: Block) -> str:
    """Return the summary. Without a summary, return the answers of the user and not an empty section."""
    answered = [question for question in block.questions if question.is_answered]
    return block.summary or "\n\n".join(f"**{question.text}**\n\n{question.answer}" for question in answered)
