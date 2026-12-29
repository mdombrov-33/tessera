from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from tessera_backend.database import Base


class Revision(Base):
    __tablename__ = "annotation_revisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["project_id", "cohort_id", "capture_id"],
            [
                "analysis_cohort_members.project_id",
                "analysis_cohort_members.cohort_id",
                "analysis_cohort_members.capture_id",
            ],
        ),
    )
    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    cohort_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    capture_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    actor: Mapped[str] = mapped_column(ForeignKey("actors.id"), primary_key=True)
    observation_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    span_id: Mapped[str | None] = mapped_column(String(255))
    first_failure: Mapped[bool]
    submitted: Mapped[bool]
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
