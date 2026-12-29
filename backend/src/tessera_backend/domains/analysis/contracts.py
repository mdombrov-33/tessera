"""Inputs and results for a bounded first cohort selection."""

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tessera_backend.domains.evidence.ingestion_contract import StoredIdentifier


class AnalysisContract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateStudy(AnalysisContract):
    name: str = Field(min_length=1, max_length=255, pattern=r"^[^\x00]+$")
    purpose: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]+$")


class StudyResult(CreateStudy):
    id: str
    created_by: str
    created_at: datetime


class CreateCohort(AnalysisContract):
    purpose: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]+$")
    kind: Literal["discovery", "measurement"]
    environment_id: StoredIdentifier | None = None
    unscoped: bool = False
    method: Literal["manual", "random"]
    trace_ids: list[StoredIdentifier] = Field(default_factory=list, max_length=100)
    sample_size: int | None = Field(default=None, ge=1, le=100, strict=True)
    session_id: StoredIdentifier | None = None
    id_prefix: StoredIdentifier | None = None
    outcome: Literal["unknown", "running", "succeeded", "failed", "cancelled"] | None = None

    @model_validator(mode="after")
    def check_selection(self) -> Self:
        if self.unscoped == (self.environment_id is not None):
            raise ValueError("Choose one evidence scope")
        if self.method == "manual":
            if not self.trace_ids or self.sample_size is not None:
                raise ValueError("Manual selection requires trace IDs")
            if len(self.trace_ids) != len(set(self.trace_ids)):
                raise ValueError("Duplicate trace IDs")
        elif self.trace_ids or self.sample_size is None:
            raise ValueError("Random selection requires a sample size")
        return self


class CohortMemberResult(AnalysisContract):
    trace_id: str
    capture_id: str


class AddCohortMembers(AnalysisContract):
    reason: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]+$")
    trace_ids: list[StoredIdentifier] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        if len(self.trace_ids) != len(set(self.trace_ids)):
            raise ValueError("Duplicate trace IDs")
        return self


class CohortAdditionResult(AnalysisContract):
    id: str
    reason: str
    trace_ids: list[str]
    created_by: str
    created_at: datetime


class CohortResult(AnalysisContract):
    id: str
    study_id: str
    purpose: str
    created_by: str
    created_at: datetime
    selection: CreateCohort
    frame_size: int = Field(description="Number of matching retained traces at initial selection.")
    inclusion_probability: float | None = Field(
        description="Probability for the initial random selection only; "
        "later manual additions have unknown probability."
    )
    sampling_frame: Literal["retained_matching_traces"] = "retained_matching_traces"
    population_representativeness: Literal["not_established"] = "not_established"
    members: list[CohortMemberResult]
    additions: list[CohortAdditionResult] = Field(default_factory=list)
