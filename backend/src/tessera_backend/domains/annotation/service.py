"""Independent open coding of immutable cohort evidence."""

from datetime import datetime
from typing import Self
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.analysis.service import require_member
from tessera_backend.domains.annotation.models import Revision
from tessera_backend.domains.errors import DomainError
from tessera_backend.domains.evidence.captures import read_capture
from tessera_backend.domains.evidence.errors import EvidenceNotFound
from tessera_backend.domains.evidence.ingestion_contract import StoredIdentifier
from tessera_backend.domains.identity.projects import lock_project_for_write, require_project_access


class RevisionConflict(DomainError):
    pass


class SaveObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    observation_id: UUID | None = None
    expected_revision: int = Field(ge=0, strict=True)
    text: str = Field(max_length=20000, pattern=r"^[^\x00]*$")
    span_id: StoredIdentifier | None = None
    first_failure: bool
    submitted: bool

    @model_validator(mode="after")
    def validate_submission(self) -> Self:
        if self.submitted and not self.text.strip():
            raise ValueError("Submission requires observation text")
        if (self.observation_id is None) != (self.expected_revision == 0):
            raise ValueError("Expected a revision for an existing observation")
        return self


class ObservationRevision(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    observation_id: str
    revision: int
    text: str
    span_id: str | None
    first_failure: bool
    submitted: bool
    actor: str
    saved_at: datetime


def clear_marker(session: Session, source: Revision, revision: int, *, submitted: bool) -> None:
    session.add(
        Revision(
            project_id=source.project_id,
            cohort_id=source.cohort_id,
            capture_id=source.capture_id,
            actor=source.actor,
            observation_id=source.observation_id,
            revision=revision,
            text=source.text,
            span_id=source.span_id,
            first_failure=False,
            submitted=submitted,
        )
    )


class MemberReview(BaseModel):
    project: str
    study: str
    cohort: str
    capture: str
    trace: str

    def history(
        self, engine: Engine, actor: str, *, published: bool = False
    ) -> list[ObservationRevision]:
        with Session(engine) as session:
            require_project_access(session, actor, self.project)
            require_member(session, self.project, self.study, self.cohort, self.capture, self.trace)
            query = select(Revision).filter_by(
                project_id=self.project, cohort_id=self.cohort, capture_id=self.capture
            )
            query = query.filter_by(submitted=True) if published else query.filter_by(actor=actor)
            return [
                ObservationRevision.model_validate(row)
                for row in session.scalars(
                    query.order_by(
                        Revision.actor, Revision.observation_id, Revision.revision.desc()
                    )
                )
            ]

    def save(self, engine: Engine, actor: str, body: SaveObservation) -> ObservationRevision:
        with Session(engine) as session, session.begin():
            require_project_access(session, actor, self.project)
            if not lock_project_for_write(session, self.project):
                raise EvidenceNotFound("Project unavailable")
            environment = require_member(
                session, self.project, self.study, self.cohort, self.capture, self.trace
            )
            evidence = read_capture(
                session, self.project, self.trace, self.capture, environment, selected=body.span_id
            )
            if body.span_id and evidence.selected_span is None:
                raise EvidenceNotFound("Operation unavailable in this capture")
            scope = dict(
                project_id=self.project, cohort_id=self.cohort, capture_id=self.capture, actor=actor
            )
            latest = (
                select(Revision)
                .filter_by(**scope)
                .ext(distinct_on(Revision.observation_id))
                .order_by(Revision.observation_id, Revision.revision.desc())
            )
            current = {row.observation_id: row for row in session.scalars(latest)}
            identifier = str(body.observation_id or uuid4())
            previous = current.get(identifier)
            if body.observation_id and (
                previous is None or previous.revision != body.expected_revision
            ):
                raise RevisionConflict("Observation changed or unavailable")
            # Drafts can move the private marker without changing published judgments.
            # On submission clear any previously published marker, even if a newer
            # private draft has already cleared it.
            if body.first_failure:
                published = (
                    {
                        row.observation_id: row
                        for row in session.scalars(latest.filter_by(submitted=True))
                    }
                    if body.submitted
                    else {}
                )
                for other in current.values():
                    if other.observation_id == identifier:
                        continue
                    public = published.get(other.observation_id)
                    revision = other.revision
                    if public and public.first_failure:
                        revision += 1
                        clear_marker(session, public, revision, submitted=True)
                        if other.submitted:
                            continue
                    if other.first_failure or revision != other.revision:
                        clear_marker(session, other, revision + 1, submitted=False)
            saved = Revision(
                **scope,
                observation_id=identifier,
                revision=body.expected_revision + 1,
                text=body.text,
                span_id=body.span_id,
                first_failure=body.first_failure,
                submitted=body.submitted,
            )
            session.add(saved)
            session.flush()
            return ObservationRevision.model_validate(saved)
