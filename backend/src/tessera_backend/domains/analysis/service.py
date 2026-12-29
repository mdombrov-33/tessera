"""Authorized studies and immutable initial cohort selection."""

import random
import uuid
from itertools import groupby

from pydantic import TypeAdapter
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from tessera_backend.domains.analysis.contracts import (
    AddCohortMembers,
    CohortAdditionResult,
    CohortMemberResult,
    CohortResult,
    CreateCohort,
    CreateStudy,
    OutcomeStratum,
    StudyResult,
)
from tessera_backend.domains.analysis.models import Cohort, CohortAddition, CohortMember, Study
from tessera_backend.domains.analysis.repository import AnalysisRepository
from tessera_backend.domains.errors import DomainError
from tessera_backend.domains.evidence.captures import create_locked_capture
from tessera_backend.domains.evidence.errors import EvidenceNotFound
from tessera_backend.domains.evidence.ingestion_contract import TraceSummary
from tessera_backend.domains.evidence.selection import select_locked_traces
from tessera_backend.domains.identity.projects import lock_project_for_write, require_project_access

MAX_FRAME = 10000
MAX_TARGETED = 100
MAX_COHORT_MEMBERS = 1000
_STRATA = TypeAdapter(list[OutcomeStratum])


class StudyNotFound(DomainError):
    pass


class InvalidCohort(DomainError):
    pass


def _sample_by_outcome(
    frame: list[TraceSummary], limit: int
) -> tuple[list[TraceSummary], list[OutcomeStratum]]:
    if not frame:
        raise InvalidCohort("No retained traces match these filters.")
    chosen: list[TraceSummary] = []
    strata = []
    rng = random.SystemRandom()
    ordered = sorted(frame, key=lambda trace: trace.outcome)
    for outcome, group in groupby(ordered, key=lambda trace: trace.outcome):
        eligible = list(group)
        sample = rng.sample(eligible, min(limit, len(eligible)))
        chosen.extend(sample)
        strata.append(
            OutcomeStratum(
                outcome=outcome,
                frame_size=len(eligible),
                trace_ids=sorted(trace.id for trace in sample),
                inclusion_probability=len(sample) / len(eligible),
            )
        )
    return chosen, strata


def _initial_selection(cohort: Cohort) -> CreateCohort:
    return CreateCohort.model_validate(
        {
            key: value
            for key, value in cohort.selection_json.items()
            if key not in {"frame_size", "inclusion_probability", "strata"}
        }
    )


def _capture_members(
    repo: AnalysisRepository, cohort: Cohort, trace_ids: list[str]
) -> list[CohortMemberResult]:
    """Bind traces to captures in the caller's authorized, project-locked transaction."""
    environment = _initial_selection(cohort).environment_id
    members = []
    for trace_id in trace_ids:
        try:
            capture_id = create_locked_capture(
                repo.session, cohort.project_id, trace_id, environment
            )
        except EvidenceNotFound as exc:
            raise InvalidCohort("A selected trace is unavailable in the cohort scope") from exc
        repo.add_member(
            CohortMember(
                project_id=cohort.project_id,
                cohort_id=cohort.id,
                trace_id=trace_id,
                capture_id=capture_id,
            )
        )
        members.append(CohortMemberResult(trace_id=trace_id, capture_id=capture_id))
    return members


def require_member(
    session: Session, project: str, study: str, cohort_id: str, capture: str, trace: str
) -> str | None:
    cohort = AnalysisRepository(session).cohort(project, cohort_id)
    member = session.get(CohortMember, (project, cohort_id, trace))
    if cohort is None or cohort.study_id != study or member is None or member.capture_id != capture:
        raise StudyNotFound("Cohort member not found")
    return _initial_selection(cohort).environment_id


class AnalysisService:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def create_study(self, actor: str, project: str, body: CreateStudy) -> StudyResult:
        with Session(self.engine) as session, session.begin():
            require_project_access(session, actor, project)
            study = Study(
                project_id=project,
                id=str(uuid.uuid4()),
                name=body.name,
                purpose=body.purpose,
                created_by=actor,
            )
            AnalysisRepository(session).add_study(study)
            return StudyResult(
                id=study.id,
                name=study.name,
                purpose=study.purpose,
                created_by=actor,
                created_at=study.created_at,
            )

    def list_studies(self, actor: str, project: str, after: str | None = None) -> list[StudyResult]:
        with Session(self.engine) as session:
            require_project_access(session, actor, project)
            studies = AnalysisRepository(session).studies(project, after)
            return [
                StudyResult(
                    id=s.id,
                    name=s.name,
                    purpose=s.purpose,
                    created_by=s.created_by,
                    created_at=s.created_at,
                )
                for s in studies
            ]

    def create_cohort(
        self, actor: str, project: str, study_id: str, body: CreateCohort
    ) -> CohortResult:
        with Session(self.engine) as session, session.begin():
            require_project_access(session, actor, project)
            if not lock_project_for_write(session, project):
                raise StudyNotFound("Study not found")
            repo = AnalysisRepository(session)
            if repo.study(project, study_id) is None:
                raise StudyNotFound("Study not found")
            frame = select_locked_traces(
                session,
                project,
                body.environment_id,
                body.session_id,
                body.id_prefix,
                body.outcome,
                MAX_TARGETED if body.method == "targeted" else MAX_FRAME,
            )
            if len(frame) > MAX_FRAME:
                raise InvalidCohort("Selection frame too large")
            strata: list[OutcomeStratum] = []
            if body.method == "stratified":
                assert body.per_outcome is not None
                chosen, strata = _sample_by_outcome(frame, body.per_outcome)
                probability = None
            elif body.method == "manual":
                by_id = {trace.id: trace for trace in frame}
                if any(trace_id not in by_id for trace_id in body.trace_ids):
                    raise InvalidCohort("Invalid selection")
                chosen = [by_id[trace_id] for trace_id in body.trace_ids]
                probability = None
            elif body.method == "targeted":
                if not frame:
                    raise InvalidCohort("No retained traces match this outcome and filters.")
                if len(frame) > MAX_TARGETED:
                    raise InvalidCohort(
                        f"More than {MAX_TARGETED} traces match. Narrow filters or sample randomly."
                    )
                chosen = frame
                probability = None
            else:
                assert body.sample_size is not None
                if body.sample_size > len(frame):
                    raise InvalidCohort("Sample exceeds selection frame")
                chosen = random.SystemRandom().sample(frame, body.sample_size)
                probability = body.sample_size / len(frame)
            selection = body.model_dump(mode="json")
            selection["frame_size"] = len(frame)
            selection["inclusion_probability"] = probability
            if strata:
                selection["strata"] = [group.model_dump(mode="json") for group in strata]
            cohort = Cohort(
                project_id=project,
                id=str(uuid.uuid4()),
                study_id=study_id,
                purpose=body.purpose,
                selection_json=selection,
                created_by=actor,
            )
            repo.add_cohort(cohort)
            members = _capture_members(repo, cohort, sorted(trace.id for trace in chosen))
            return CohortResult(
                id=cohort.id,
                study_id=study_id,
                purpose=body.purpose,
                created_by=actor,
                created_at=cohort.created_at,
                selection=body,
                frame_size=len(frame),
                inclusion_probability=probability,
                strata=strata,
                members=members,
            )

    def read_cohort(self, actor: str, project: str, study_id: str, cohort_id: str) -> CohortResult:
        with Session(self.engine) as session:
            require_project_access(session, actor, project)
            repo = AnalysisRepository(session)
            cohort = repo.cohort(project, cohort_id)
            if cohort is None or cohort.study_id != study_id:
                raise StudyNotFound("Cohort not found")
            return self._result(repo, cohort)

    def add_members(
        self, actor: str, project: str, study_id: str, cohort_id: str, body: AddCohortMembers
    ) -> CohortResult:
        with Session(self.engine) as session, session.begin():
            require_project_access(session, actor, project)
            if not lock_project_for_write(session, project):
                raise StudyNotFound("Cohort not found")
            repo = AnalysisRepository(session)
            cohort = repo.cohort(project, cohort_id)
            if cohort is None or cohort.study_id != study_id:
                raise StudyNotFound("Cohort not found")
            existing = {member.trace_id for member in repo.members(project, cohort_id)}
            new_ids = sorted(set(body.trace_ids) - existing)
            if not new_ids:
                raise InvalidCohort("All selected traces are already in the cohort")
            if len(existing) + len(new_ids) > MAX_COHORT_MEMBERS:
                raise InvalidCohort("Cohort member limit exceeded")
            _capture_members(repo, cohort, new_ids)
            repo.add_addition(
                CohortAddition(
                    project_id=project,
                    cohort_id=cohort_id,
                    id=str(uuid.uuid4()),
                    reason=body.reason,
                    trace_ids=new_ids,
                    created_by=actor,
                )
            )
            session.flush()
            return self._result(repo, cohort)

    def list_cohorts(
        self, actor: str, project: str, study_id: str, after: str | None = None
    ) -> list[CohortResult]:
        with Session(self.engine) as session:
            require_project_access(session, actor, project)
            repo = AnalysisRepository(session)
            if repo.study(project, study_id) is None:
                raise StudyNotFound("Study not found")
            return [self._result(repo, cohort) for cohort in repo.cohorts(project, study_id, after)]

    @staticmethod
    def _result(repo: AnalysisRepository, cohort: Cohort) -> CohortResult:
        data = cohort.selection_json
        frame_size = int(str(data["frame_size"]))
        probability = data["inclusion_probability"]
        return CohortResult(
            id=cohort.id,
            study_id=cohort.study_id,
            purpose=cohort.purpose,
            created_by=cohort.created_by,
            created_at=cohort.created_at,
            selection=_initial_selection(cohort),
            strata=_STRATA.validate_python(data.get("strata", [])),
            frame_size=frame_size,
            inclusion_probability=float(str(probability)) if probability is not None else None,
            members=[
                CohortMemberResult(trace_id=m.trace_id, capture_id=m.capture_id)
                for m in repo.members(cohort.project_id, cohort.id)
            ],
            additions=[
                CohortAdditionResult(
                    id=a.id,
                    reason=a.reason,
                    trace_ids=a.trace_ids,
                    created_by=a.created_by,
                    created_at=a.created_at,
                )
                for a in repo.additions(cohort.project_id, cohort.id)
            ],
        )
