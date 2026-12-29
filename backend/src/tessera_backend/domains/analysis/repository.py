"""Analysis persistence within the caller's transaction."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from tessera_backend.domains.analysis.models import Cohort, CohortAddition, CohortMember, Study


class AnalysisRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add_study(self, study: Study) -> None:
        self.session.add(study)
        self.session.flush()

    def studies(self, project: str, after: str | None) -> list[Study]:
        query = select(Study).where(Study.project_id == project)
        if after is not None:
            query = query.where(Study.id > after)
        return list(self.session.scalars(query.order_by(Study.id).limit(100)))

    def study(self, project: str, study_id: str) -> Study | None:
        return self.session.get(Study, (project, study_id))

    def cohort(self, project: str, cohort_id: str) -> Cohort | None:
        return self.session.get(Cohort, (project, cohort_id))

    def cohorts(self, project: str, study_id: str, after: str | None) -> list[Cohort]:
        query = select(Cohort).where(Cohort.project_id == project, Cohort.study_id == study_id)
        if after is not None:
            query = query.where(Cohort.id > after)
        return list(self.session.scalars(query.order_by(Cohort.id).limit(100)))

    def add_cohort(self, cohort: Cohort) -> None:
        self.session.add(cohort)
        self.session.flush()

    def add_member(self, member: CohortMember) -> None:
        self.session.add(member)

    def add_addition(self, addition: CohortAddition) -> None:
        self.session.add(addition)

    def additions(self, project: str, cohort_id: str) -> list[CohortAddition]:
        return list(
            self.session.scalars(
                select(CohortAddition)
                .where(CohortAddition.project_id == project, CohortAddition.cohort_id == cohort_id)
                .order_by(CohortAddition.created_at, CohortAddition.id)
            )
        )

    def members(self, project: str, cohort_id: str) -> list[CohortMember]:
        return list(
            self.session.scalars(
                select(CohortMember)
                .where(CohortMember.project_id == project, CohortMember.cohort_id == cohort_id)
                .order_by(CohortMember.trace_id)
            )
        )
