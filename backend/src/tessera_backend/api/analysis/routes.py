"""Authorized analysis studies and cohorts."""

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request

from tessera_backend.api.browser_session import BrowserSession
from tessera_backend.domains.analysis.contracts import (
    AddCohortMembers,
    CohortResult,
    CreateCohort,
    CreateStudy,
    StudyResult,
)
from tessera_backend.domains.analysis.service import AnalysisService
from tessera_backend.domains.annotation.service import (
    MemberReview,
    ObservationRevision,
    SaveObservation,
)

ResourceId = Annotated[str, Path(pattern=r"^[^\x00]+$")]
Cursor = Annotated[str | None, Query(pattern=r"^[^\x00]*$")]


def analysis_router(service: AnalysisService, browser: BrowserSession) -> APIRouter:
    router = APIRouter(prefix="/api/v1/projects/{project_id}/analysis")

    @router.post("/studies")
    def create_study(project_id: ResourceId, body: CreateStudy, request: Request) -> StudyResult:
        return service.create_study(browser.require_csrf(request), project_id, body)

    @router.get("/studies")
    def list_studies(
        project_id: ResourceId, request: Request, after: Cursor = None
    ) -> list[StudyResult]:
        return service.list_studies(browser.actor(request), project_id, after)

    @router.post("/studies/{study_id}/cohorts")
    def create_cohort(
        project_id: ResourceId, study_id: ResourceId, body: CreateCohort, request: Request
    ) -> CohortResult:
        return service.create_cohort(browser.require_csrf(request), project_id, study_id, body)

    @router.get("/studies/{study_id}/cohorts")
    def list_cohorts(
        project_id: ResourceId, study_id: ResourceId, request: Request, after: Cursor = None
    ) -> list[CohortResult]:
        return service.list_cohorts(browser.actor(request), project_id, study_id, after)

    @router.get("/studies/{study_id}/cohorts/{cohort_id}")
    def read_cohort(
        project_id: ResourceId, study_id: ResourceId, cohort_id: ResourceId, request: Request
    ) -> CohortResult:
        return service.read_cohort(browser.actor(request), project_id, study_id, cohort_id)

    @router.post("/studies/{study_id}/cohorts/{cohort_id}/additions")
    def add_members(
        project_id: ResourceId,
        study_id: ResourceId,
        cohort_id: ResourceId,
        body: AddCohortMembers,
        request: Request,
    ) -> CohortResult:
        return service.add_members(
            browser.require_csrf(request), project_id, study_id, cohort_id, body
        )

    observations = "/studies/{study_id}/cohorts/{cohort_id}/members/{capture_id}/observations"

    @router.get(observations)
    def history(
        project_id: ResourceId,
        study_id: ResourceId,
        cohort_id: ResourceId,
        capture_id: ResourceId,
        trace: str,
        request: Request,
        published: bool = False,
    ) -> list[ObservationRevision]:
        member = MemberReview(
            project=project_id, study=study_id, cohort=cohort_id, capture=capture_id, trace=trace
        )
        return member.history(service.engine, browser.actor(request), published=published)

    @router.post(observations)
    def save(
        project_id: ResourceId,
        study_id: ResourceId,
        cohort_id: ResourceId,
        capture_id: ResourceId,
        trace: str,
        request: Request,
        body: SaveObservation,
    ) -> ObservationRevision:
        member = MemberReview(
            project=project_id, study=study_id, cohort=cohort_id, capture=capture_id, trace=trace
        )
        return member.save(service.engine, browser.require_csrf(request), body)

    return router
