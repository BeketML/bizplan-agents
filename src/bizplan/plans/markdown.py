"""The Markdown text of a revision."""

from collections.abc import Iterable

from bizplan.plans.models import Section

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


def write_markdown(sections: Iterable[Section], language: str) -> str:
    """The sections must be in the order of the plan."""
    parts = [f"# {section.number}. {section.title}\n\n{_section_text(section)}".rstrip() for section in sections]
    parts.append(f"# Disclaimer\n\n<small>*{DISCLAIMERS[language]}*</small>")
    return "\n\n---\n\n".join(parts)


def _section_text(section: Section) -> str:
    """Return the summary. Without a summary, return the answers of the user and not an empty text."""
    answered = [question for question in section.questions if question.answer]
    return section.summary or "\n\n".join(f"**{question.text}**\n\n{question.answer}" for question in answered)
