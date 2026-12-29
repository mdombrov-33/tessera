"""Persistent study and cohort records owned by Analysis."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from tessera_backend.database import Base


class Study(Base):
    __tablename__ = "analysis_studies"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    purpose: Mapped[str] = mapped_column(String(2000), nullable=False)
    created_by: Mapped[str] = mapped_column(ForeignKey("actors.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Cohort(Base):
    __tablename__ = "analysis_cohorts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "study_id"], ["analysis_studies.project_id", "analysis_studies.id"]
        ),
    )

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    study_id: Mapped[str] = mapped_column(String(36), nullable=False)
    purpose: Mapped[str] = mapped_column(String(2000), nullable=False)
    selection_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    created_by: Mapped[str] = mapped_column(ForeignKey("actors.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CohortMember(Base):
    __tablename__ = "analysis_cohort_members"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "cohort_id"], ["analysis_cohorts.project_id", "analysis_cohorts.id"]
        ),
        UniqueConstraint("project_id", "cohort_id", "capture_id"),
    )

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    cohort_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    capture_id: Mapped[str] = mapped_column(String(36), nullable=False)


class CohortAddition(Base):
    __tablename__ = "analysis_cohort_additions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "cohort_id"], ["analysis_cohorts.project_id", "analysis_cohorts.id"]
        ),
    )

    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    cohort_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    reason: Mapped[str] = mapped_column(String(2000), nullable=False)
    trace_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    created_by: Mapped[str] = mapped_column(ForeignKey("actors.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
