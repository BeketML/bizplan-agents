"""The work on one plan during one request."""

import logging

from bizplan.agents.planner.summaries import SummaryWriter
from bizplan.plans.client import PlanClient
from bizplan.plans.markdown import write_markdown
from bizplan.plans.models import Section, SectionStatus
from bizplan.plans.revision_store import RevisionStore

logger = logging.getLogger(__name__)


class PlanSession:
    def __init__(
        self, plan_id: str, language: str, plans: PlanClient, summary_writer: SummaryWriter, revisions: RevisionStore
    ):
        self.plan_id = plan_id
        self.revision: int | None = None  # set when this request creates a revision
        self._language = language
        self._plans = plans
        self._summary_writer = summary_writer
        self._revisions = revisions

    def sections(self) -> list[Section]:
        return self._plans.sections(self.plan_id)

    def summarize(self, sections: list[Section]) -> bool:
        """Summarize the changed sections. Return False if there are none."""
        changed = [section for section in sections if section.status == SectionStatus.CHANGED]
        for section in changed:
            try:
                self._plans.save_summary(section, self._summary_writer.write(section))
            except Exception:  # the revision then contains the answers
                logger.exception("Cannot summarize section %s of plan %s", section.section_id, self.plan_id)
        return bool(changed)

    def create_revision(self) -> None:
        self.revision = self._revisions.save(self.plan_id, write_markdown(self.sections(), self._language))
        try:
            self._plans.save_latest_revision(self.plan_id, self.revision)
        except Exception:  # the revision is in S3, so the request is successful
            logger.exception("Cannot save the number of the latest revision of plan %s", self.plan_id)
